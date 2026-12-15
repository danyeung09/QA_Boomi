import base64
import json
import threading
import unittest
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer

from tests import make_client


def record(execution_id, **fields):
    return {
        "@type": "ExecutionRecord",
        "executionId": execution_id,
        "executionTime": "2026-12-14T10:00:00Z",
        "status": "COMPLETE",
        "executionDuration": ["Long", 3832],
        "processName": "Orders",
        "atomName": "Prod Atom",
        "message": "",
        **fields,
    }


class FakeBoomi(BaseHTTPRequestHandler):
    """Follows Boomi's documented ExecutionRecord query/queryMore contract."""

    pages: list = []  # list of record lists
    override = None  # (status, body) to return instead

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"])).decode()
        expected_auth = "Basic " + base64.b64encode(b"user:secret").decode()
        if self.headers["Authorization"] != expected_auth:
            return self.reply(401, "")
        if self.override:
            return self.reply(*self.override)
        if self.headers["Accept"] != "application/json":
            return self.reply(200, "<QueryResult/>")

        if self.path == "/acct/ExecutionRecord/query":
            expression = json.loads(body)["QueryFilter"]["expression"]
            if expression.get("operator") != "GREATER_THAN" or expression["property"] != "executionTime":
                return self.reply(400, "bad filter")
            index = 0
        elif self.path == "/acct/ExecutionRecord/queryMore":
            if self.headers["Content-Type"] != "text/plain" or not body.startswith("token-"):
                return self.reply(400, "bad token")
            index = int(body.removeprefix("token-"))
        else:
            return self.reply(404, "")

        result = {"@type": "QueryResult", "result": self.pages[index]}
        if index + 1 < len(self.pages):
            result["queryToken"] = f"token-{index + 1}"
        self.reply(200, json.dumps(result))

    def reply(self, status, text):
        self.send_response(status)
        self.send_header("Content-Length", str(len(text)))
        self.end_headers()
        self.wfile.write(text.encode())

    def log_message(self, *args):
        pass


class BoomiSyncTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server = HTTPServer(("127.0.0.1", 0), FakeBoomi)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        cls.addClassCleanup(server.server_close)
        cls.addClassCleanup(server.shutdown)
        cls.base_url = f"http://127.0.0.1:{server.server_port}"
        cls.client = cls.enterClassContext(make_client())

    def setUp(self):
        FakeBoomi.pages, FakeBoomi.override = [[]], None
        self.env_id = self.make_env()

    def make_env(self, **fields):
        payload = {"name": "e", "account_id": "acct", "username": "user", "token": "secret"}
        payload |= {"base_url": self.base_url, **fields}
        return self.client.post("/environments", json=payload).json()["id"]

    def sync(self, env_id=None):
        resp = self.client.post(f"/executions/sync?environment_id={env_id or self.env_id}")
        self.assertEqual(resp.status_code, 200)
        return resp.json()

    def synced(self):
        params = {"environment_id": self.env_id, "limit": 1000}
        rows = self.client.get("/executions", params=params).json()
        return {r["boomi_execution_id"]: r for r in rows}

    def test_follows_all_pages(self):
        FakeBoomi.pages = [[record(f"page{p}-{i}") for i in range(100)] for p in range(3)]
        self.assertEqual(self.sync()["synced_count"], 300)
        self.assertEqual(len(self.synced()), 300)

    def test_resync_and_repeats_do_not_duplicate(self):
        FakeBoomi.pages = [[record("dup", status="INPROCESS")], [record("dup")]]
        for _ in range(2):
            self.assertEqual(self.sync()["synced_count"], 1)
        self.assertEqual([r["status"] for r in self.synced().values()], ["COMPLETE"])

    def test_field_parsing(self):
        FakeBoomi.pages = [[
            record("wrapped"),
            record("plain", executionDuration=4523),
            record("millis", executionTime="2026-12-14T10:00:00.500Z", executionDuration=500),
            record("running", status="INPROCESS", executionDuration=0),
            record("missing", executionTime=None, executionDuration=None, processName=None, message=None),
        ]]
        self.assertTrue(self.sync()["success"])
        rows = self.synced()
        self.assertEqual(rows["wrapped"]["finished_at"], "2026-12-14T10:00:03.832000Z")
        self.assertEqual(rows["plain"]["finished_at"], "2026-12-14T10:00:04.523000Z")
        self.assertEqual(rows["millis"]["finished_at"], "2026-12-14T10:00:01Z")
        self.assertIsNone(rows["running"]["finished_at"])
        self.assertIsNone(rows["missing"]["started_at"])
        self.assertEqual(rows["missing"]["process_name"], "")

    def test_list_is_newest_first_and_pages_do_not_overlap(self):
        # Oldest synced last; ties on start time; one record with no start time.
        times = [f"2026-12-14T{hour:02}:00:00Z" for hour in (12, 11, 11, 11, 10)]
        FakeBoomi.pages = [[record("none", executionTime=None)]
                           + [record(f"o{i}", executionTime=t) for i, t in enumerate(times)]]
        self.sync()
        seen = []
        for offset in (0, 2, 4, 6):
            params = {"environment_id": self.env_id, "limit": 2, "offset": offset}
            seen += [r["boomi_execution_id"] for r in self.client.get("/executions", params=params).json()]
        self.assertEqual(seen, ["o0", "o3", "o2", "o1", "o4", "none"])

    def test_failed_count_uses_execution_time_and_includes_aborted(self):
        def failed():
            return self.client.get("/dashboard/summary").json()["failed_executions_24h"]

        def ago(hours):
            return (datetime.utcnow() - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")

        before = failed()
        FakeBoomi.pages = [[
            record("f-error", status="ERROR", executionTime=ago(1)),
            record("f-aborted", status="ABORTED", executionTime=ago(23)),
            record("f-no-time", status="ERROR", executionTime=None),
            record("f-old", status="ERROR", executionTime=ago(30)),
            record("f-ok", executionTime=ago(1)),
        ]]
        self.sync()
        self.assertEqual(failed() - before, 3)

    def test_boomi_errors_are_reported(self):
        for override in [(503, "rate limited"), (200, "<xml/>"), (200, "[]")]:
            with self.subTest(override):
                FakeBoomi.override = override
                result = self.sync()
                self.assertFalse(result["success"])
                self.assertIn(override[1], result["message"])

    def test_invalid_base_url_is_reported(self):
        env_id = self.make_env(base_url="http://host:notaport")
        self.assertFalse(self.sync(env_id)["success"])
        self.assertFalse(self.client.post(f"/environments/{env_id}/test-connection").json()["success"])

    def test_connection_check(self):
        check = lambda env_id: self.client.post(f"/environments/{env_id}/test-connection").json()  # noqa: E731
        self.assertTrue(check(self.env_id)["success"])
        self.assertIn("Authentication failed", check(self.make_env(token="wrong"))["message"])
        FakeBoomi.override = (403, "")
        self.assertIn("Access denied", check(self.env_id)["message"])


if __name__ == "__main__":
    unittest.main()

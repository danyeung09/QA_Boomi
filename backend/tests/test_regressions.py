import logging
import threading
import unittest
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

from app import models
from app.database import SessionLocal
from app.scheduler import build_cron_trigger
from app.services import suite_execution
from tests import make_client

STATUS_200 = '[{"type": "status_code", "value": 200}]'


class _Handler(BaseHTTPRequestHandler):
    hits = 0

    def do_GET(self):
        type(self).hits += 1
        body = b'{"message": "hello"}'
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server = HTTPServer(("127.0.0.1", 0), _Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        cls.addClassCleanup(server.server_close)
        cls.addClassCleanup(server.shutdown)
        cls.url = f"http://127.0.0.1:{server.server_port}/"
        cls.client = cls.enterClassContext(make_client())

    def make_suite(self, environment_id=None):
        resp = self.client.post("/test-suites", json={"name": "s", "environment_id": environment_id})
        return resp.json()["id"]

    def add_case(self, suite_id, **fields):
        payload = {"name": "c", "url_template": self.url, "assertions_json": STATUS_200, **fields}
        return self.client.post(f"/test-suites/{suite_id}/test-cases", json=payload)

    def add_raw_case(self, suite_id, **fields):
        """Insert directly, bypassing API validation (as older rows may have)."""
        with SessionLocal() as db:
            values = {"name": "c", "url_template": self.url, "assertions_json": STATUS_200, **fields}
            db.add(models.TestCase(suite_id=suite_id, **values))
            db.commit()

    def run_suite(self, suite_id):
        resp = self.client.post(f"/test-suites/{suite_id}/run")
        self.assertEqual(resp.status_code, 200)
        run = resp.json()
        self.assertIsNotNone(run["finished_at"])
        return run

    def test_deleting_environment_keeps_suite_and_history(self):
        env_id = self.client.post("/environments", json={"name": "e"}).json()["id"]
        suite_id = self.make_suite(env_id)
        self.add_case(suite_id)
        run_id = self.run_suite(suite_id)["id"]
        schedule = {"suite_id": suite_id, "cron_expression": "0 0 1 1 *"}
        schedule_id = self.client.post("/schedules", json=schedule).json()["id"]

        self.assertEqual(self.client.delete(f"/environments/{env_id}").status_code, 204)

        suite = self.client.get(f"/test-suites/{suite_id}").json()
        self.assertIsNone(suite["environment_id"])
        self.assertEqual(len(suite["test_cases"]), 1)
        self.assertEqual(len(self.client.get(f"/test-runs/{run_id}").json()["results"]), 1)
        self.assertIn(schedule_id, [s["id"] for s in self.client.get("/schedules").json()])

    def test_valid_case_passes(self):
        suite_id = self.make_suite()
        self.assertEqual(self.add_case(suite_id).status_code, 201)
        self.assertEqual(self.run_suite(suite_id)["status"], "pass")

    def test_empty_suite_is_error(self):
        self.assertEqual(self.run_suite(self.make_suite())["status"], "error")

    BAD_FIELDS = [
        {"assertions_json": '[{"type": "status_code", "value": 500},]'},
        {"assertions_json": '{"type": "status_code", "value": 200}'},
        {"assertions_json": "[1]"},
        {"assertions_json": '[{"type": "nope", "value": 1}]'},
        {"assertions_json": '[{"type": "contains"}]'},
        {"assertions_json": '[{"type": "status_code", "value": "200"}]'},
        {"assertions_json": '[{"type": "max_response_ms", "value": "2000"}]'},
        {"assertions_json": '[{"type": "json_path", "value": 1}]'},
        {"headers_json": "{bad"},
        {"headers_json": "[1]"},
        {"headers_json": '{"X": 1}'},
    ]

    def test_bad_fields_rejected_on_create_and_update(self):
        suite_id = self.make_suite()
        case_id = self.add_case(suite_id).json()["id"]
        for fields in self.BAD_FIELDS:
            with self.subTest(fields):
                self.assertEqual(self.add_case(suite_id, **fields).status_code, 422)
                resp = self.client.put(f"/test-suites/{suite_id}/test-cases/{case_id}", json=fields)
                self.assertEqual(resp.status_code, 422)

    def test_bad_stored_case_is_error_and_does_not_abort_run(self):
        for fields in [*self.BAD_FIELDS, {"assertions_json": "[]"}]:
            with self.subTest(fields):
                suite_id = self.make_suite()
                self.add_raw_case(suite_id, order=1, **fields)
                self.add_raw_case(suite_id, order=2)
                hits = _Handler.hits
                run = self.run_suite(suite_id)
                self.assertEqual(run["status"], "error")
                self.assertEqual([r["status"] for r in run["results"]], ["error", "pass"])
                self.assertIn("Invalid test case", run["results"][0]["error_message"])
                self.assertEqual(_Handler.hits, hits + 1)  # bad case sent nothing

    def test_unexpected_exception_is_recorded(self):
        suite_id = self.make_suite()
        self.add_case(suite_id)
        self.add_case(suite_id)
        real = suite_execution.run_test_case
        effects = iter([RuntimeError("boom"), None])

        def flaky(case):
            exc = next(effects)
            if exc:
                raise exc
            return real(case)

        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)
        with mock.patch.object(suite_execution, "run_test_case", flaky):
            run = self.run_suite(suite_id)
        self.assertEqual([r["status"] for r in run["results"]], ["error", "pass"])
        self.assertIn("boom", run["results"][0]["error_message"])


class CronWeekdayTests(unittest.TestCase):
    def fire_days(self, day_of_week):
        trigger = build_cron_trigger(f"0 9 * * {day_of_week}")
        trigger.timezone = timezone.utc
        now = datetime(2026, 1, 4, tzinfo=timezone.utc)  # a Sunday
        end = now + timedelta(days=7)
        days, previous = [], None
        while (fire := trigger.get_next_fire_time(previous, now)) < end:
            days.append(fire.strftime("%a"))
            previous, now = fire, fire + timedelta(seconds=1)
        return " ".join(days)

    def test_standard_crontab_weekdays(self):
        everyday = "Sun Mon Tue Wed Thu Fri Sat"
        for field, expected in {
            "*": everyday,
            "0-6": everyday,
            "1-7": everyday,
            "1-5": "Mon Tue Wed Thu Fri",
            "mon-fri": "Mon Tue Wed Thu Fri",
            "MON": "Mon",
            "0": "Sun",
            "7": "Sun",
            "6,0": "Sun Sat",
            "5-7": "Sun Fri Sat",
            "sat-sun": "Sun Sat",
            "*/2": "Sun Tue Thu Sat",
            "1-5/2": "Mon Wed Fri",
        }.items():
            with self.subTest(field):
                self.assertEqual(self.fire_days(field), expected)

    def test_invalid_expressions_raise_value_error(self):
        for expression in ["garbage", "0 9 * *", "0 9 * * 8", "0 9 * * 5-1", "0 9 * * */0", "0 9 * * xyz", "0 9 * * 1,"]:
            with self.subTest(expression), self.assertRaises(ValueError):
                build_cron_trigger(expression)


if __name__ == "__main__":
    unittest.main()

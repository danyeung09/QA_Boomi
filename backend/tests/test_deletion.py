import tempfile
import unittest
from pathlib import Path

from sqlalchemy import create_engine, inspect, text

from app import models
from app.database import SessionLocal, init_db
from tests import make_client


class DeletionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = cls.enterClassContext(make_client())

    def make_suite_with_run(self):
        """A suite with cases "keep" and "drop", run once (no assertions, so no requests)."""
        suite_id = self.client.post("/test-suites", json={"name": "s"}).json()["id"]
        ids = {}
        for name in ("keep", "drop"):
            payload = {"name": name, "url_template": "http://unused", "body_json": '{"pw": "x"}'}
            payload["headers_json"] = '{"Authorization": "Bearer secret"}'
            url = f"/test-suites/{suite_id}/test-cases"
            ids[name] = self.client.post(url, json=payload).json()["id"]
        run = self.client.post(f"/test-suites/{suite_id}/run").json()
        return suite_id, ids["drop"], run

    def test_deleted_case_keeps_history_but_stops_running(self):
        suite_id, case_id, run = self.make_suite_with_run()
        case_url = f"/test-suites/{suite_id}/test-cases/{case_id}"
        self.assertEqual(self.client.delete(case_url).status_code, 204)

        self.assertEqual(self.client.get(f"/test-runs/{run['id']}").json(), run)
        self.assertEqual([r["case_name"] for r in run["results"]], ["keep", "drop"])
        self.assertIn("drop", self.client.get(f"/test-runs/{run['id']}/export.csv").text)

        cases = self.client.get(f"/test-suites/{suite_id}").json()["test_cases"]
        self.assertEqual([c["name"] for c in cases], ["keep"])
        new_run = self.client.post(f"/test-suites/{suite_id}/run").json()
        self.assertEqual([r["case_name"] for r in new_run["results"]], ["keep"])

        self.assertEqual(self.client.delete(case_url).status_code, 404)
        self.assertEqual(self.client.put(case_url, json={"name": "x"}).status_code, 404)
        with SessionLocal() as db:
            case = db.get(models.TestCase, case_id)
            self.assertEqual((case.headers_json, case.body_json), ("{}", ""))

    def test_deleting_suite_removes_deleted_cases_too(self):
        suite_id, case_id, run = self.make_suite_with_run()
        self.client.delete(f"/test-suites/{suite_id}/test-cases/{case_id}")
        self.assertEqual(self.client.delete(f"/test-suites/{suite_id}").status_code, 204)
        with SessionLocal() as db:
            self.assertEqual(db.query(models.TestCase).filter_by(suite_id=suite_id).count(), 0)
            self.assertEqual(db.query(models.TestResult).filter_by(run_id=run["id"]).count(), 0)

    def test_deleting_environment_removes_only_its_execution_records(self):
        env_ids = [self.client.post("/environments", json={"name": n}).json()["id"] for n in "ab"]
        with SessionLocal() as db:
            for env_id in env_ids:
                db.add(models.ExecutionRecord(boomi_execution_id=f"del-{env_id}", environment_id=env_id))
            db.commit()

        self.assertEqual(self.client.delete(f"/environments/{env_ids[0]}").status_code, 204)

        def count(env_id):
            return len(self.client.get("/executions", params={"environment_id": env_id}).json())

        self.assertEqual([count(env_id) for env_id in env_ids], [0, 1])


class UpgradeTests(unittest.TestCase):
    def test_adds_missing_column_once_and_keeps_rows(self):
        with tempfile.TemporaryDirectory() as folder:
            engine = create_engine(f"sqlite:///{Path(folder, 'old.db').as_posix()}")
            init_db(engine)
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE test_cases DROP COLUMN deleted_at"))
                connection.execute(text(
                    'INSERT INTO test_cases (suite_id, name, "order", method, url_template,'
                    " headers_json, body_json, assertions_json)"
                    " VALUES (1, 'old', 1, 'GET', 'http://x', '{}', '', '[]')"
                ))
            for _ in range(2):
                init_db(engine)
            self.assertIn("deleted_at", [c["name"] for c in inspect(engine).get_columns("test_cases")])
            with engine.connect() as connection:
                rows = connection.execute(text("SELECT name, deleted_at FROM test_cases")).all()
            self.assertEqual(rows, [("old", None)])
            engine.dispose()


if __name__ == "__main__":
    unittest.main()

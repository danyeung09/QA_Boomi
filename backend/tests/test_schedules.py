import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from apscheduler.triggers.cron import CronTrigger

from app import models
from app.database import SessionLocal
from app.scheduler import scheduler
from tests import make_client

YEARLY = "0 0 1 1 *"


class ScheduleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = cls.enterClassContext(make_client())
        cls.suite_id = cls.client.post("/test-suites", json={"name": "s"}).json()["id"]

    def create(self, cron=YEARLY, **fields):
        payload = {"suite_id": self.suite_id, "cron_expression": cron, **fields}
        return self.client.post("/schedules", json=payload)

    def update(self, schedule_id, **fields):
        return self.client.put(f"/schedules/{schedule_id}", json=fields)

    def get(self, schedule_id):
        return next(s for s in self.client.get("/schedules").json() if s["id"] == schedule_id)

    def job(self, schedule_id):
        return scheduler.get_job(f"schedule-{schedule_id}")

    def test_rejected_edit_changes_nothing(self):
        before = self.create().json()
        for fields in ({"cron_expression": "garbage"}, {"cron_expression": "bad", "enabled": False}):
            with self.subTest(fields):
                self.assertEqual(self.update(before["id"], **fields).status_code, 400)
                self.assertEqual(self.get(before["id"]), before)
                self.assertIsNotNone(self.job(before["id"]))

    def test_rejected_create_saves_nothing(self):
        before = self.client.get("/schedules").json()
        for enabled in (True, False):
            self.assertEqual(self.create("garbage", enabled=enabled).status_code, 400)
        self.assertEqual(self.client.get("/schedules").json(), before)

    def test_valid_edit_reschedules(self):
        before = self.create().json()
        resp = self.update(before["id"], cron_expression="0 0 1 6 *")
        self.assertEqual(resp.status_code, 200)
        self.assertNotEqual(resp.json()["next_run_at"], before["next_run_at"])

    def test_disable_and_enable(self):
        schedule_id = self.create().json()["id"]
        self.assertIsNone(self.update(schedule_id, enabled=False).json()["next_run_at"])
        self.assertIsNone(self.job(schedule_id))
        self.assertIsNotNone(self.update(schedule_id, enabled=True).json()["next_run_at"])
        self.assertIsNotNone(self.job(schedule_id))

    def test_schedule_already_stored_with_bad_cron(self):
        with SessionLocal() as db:
            schedule = models.Schedule(suite_id=self.suite_id, cron_expression="bad", enabled=True)
            db.add(schedule)
            db.commit()
            schedule_id = schedule.id
        self.assertEqual(self.update(schedule_id, enabled=False).status_code, 200)
        self.assertEqual(self.update(schedule_id, enabled=True).status_code, 400)
        self.assertFalse(self.get(schedule_id)["enabled"])

    def test_times_are_explicit_utc(self):
        # Pin a zone that is never UTC, so this fails wherever local time is stored.
        zone = timezone(timedelta(hours=-8))
        trigger = CronTrigger.from_crontab(YEARLY, timezone=zone)
        with mock.patch("app.scheduler.build_cron_trigger", return_value=trigger):
            schedule = self.create().json()
        self.assertIn("T08:00:00", schedule["next_run_at"])  # midnight at UTC-8
        self.assertTrue(schedule["next_run_at"].endswith("Z"))
        self.assertEqual(
            datetime.fromisoformat(schedule["next_run_at"]), self.job(schedule["id"]).next_run_time
        )

        run = self.client.post(f"/test-suites/{self.suite_id}/run").json()
        age = datetime.now(timezone.utc) - datetime.fromisoformat(run["started_at"])
        self.assertLess(abs(age), timedelta(minutes=1))
        self.assertTrue(run["finished_at"].endswith("Z"))


if __name__ == "__main__":
    unittest.main()

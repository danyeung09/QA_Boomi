import re
from datetime import datetime, timezone

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app import models
from app.database import SessionLocal
from app.services.suite_execution import execute_suite

scheduler = BackgroundScheduler()

# Indexed by standard crontab weekday number (0 = Sunday).
_CRON_WEEKDAYS = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"]
_WEEKDAY_PART_RE = re.compile(r"(?:\*|(?P<first>\w+)(?:-(?P<last>\w+))?)(?:/(?P<step>\d+))?")


def _weekday_number(token: str) -> int:
    if token.lower() in _CRON_WEEKDAYS:
        return _CRON_WEEKDAYS.index(token.lower())
    if token.isdecimal() and int(token) <= 7:
        return int(token)
    raise ValueError(f"Invalid day of week {token!r}")


def _normalize_day_of_week(field: str) -> str:
    """Expand a crontab day-of-week field into explicit weekday names.

    APScheduler numbers weekdays from 0 = Monday, whereas crontab uses
    0 (or 7) = Sunday. Names mean the same thing in both.
    """
    if field == "*":
        return field

    days: set[int] = set()
    for part in field.split(","):
        match = _WEEKDAY_PART_RE.fullmatch(part)
        if not match:
            raise ValueError(f"Invalid day of week {part!r}")

        step = int(match["step"] or 1)
        if step == 0:
            raise ValueError("Day of week step must be higher than 0")

        if match["first"] is None:
            first, last = 0, 6
        else:
            first = _weekday_number(match["first"])
            if match["last"]:
                last = _weekday_number(match["last"])
                if last == 0 and first > 0:
                    last = 7  # e.g. "sat-sun"
            else:
                last = 6 if match["step"] and first <= 6 else first
        if first > last:
            raise ValueError(f"Invalid day of week range {part!r}")

        days.update(day % 7 for day in range(first, last + 1, step))

    return ",".join(_CRON_WEEKDAYS[day] for day in sorted(days))


def build_cron_trigger(expression: str) -> CronTrigger:
    """Build a trigger from a standard 5-field crontab expression."""
    fields = expression.split()
    if len(fields) == 5:
        fields[4] = _normalize_day_of_week(fields[4])
    return CronTrigger.from_crontab(" ".join(fields))  # rejects a wrong field count


def _job_id(schedule_id: int) -> str:
    return f"schedule-{schedule_id}"


def _next_run_utc(job) -> datetime | None:
    """The job's next run as naive UTC, which is how the database stores times."""
    if not job.next_run_time:
        return None
    return job.next_run_time.astimezone(timezone.utc).replace(tzinfo=None)


def _run_scheduled_suite(schedule_id: int) -> None:
    db = SessionLocal()
    try:
        schedule = db.get(models.Schedule, schedule_id)
        if not schedule or not schedule.enabled:
            return
        execute_suite(db, schedule.suite_id, models.TriggerType.SCHEDULE)
        schedule.last_run_at = datetime.utcnow()
        job = scheduler.get_job(_job_id(schedule_id))
        if job:
            schedule.next_run_at = _next_run_utc(job)
        db.commit()
    finally:
        db.close()


def sync_schedule(schedule: models.Schedule) -> None:
    """(Re)register a schedule's cron job with APScheduler."""
    if not schedule.enabled:
        unschedule(schedule.id)
        schedule.next_run_at = None
        return

    # Build the trigger first: if it is invalid, any existing job keeps running.
    trigger = build_cron_trigger(schedule.cron_expression)
    job = scheduler.add_job(
        _run_scheduled_suite, trigger=trigger, args=[schedule.id], id=_job_id(schedule.id), replace_existing=True
    )
    schedule.next_run_at = _next_run_utc(job)


def unschedule(schedule_id: int) -> None:
    job = scheduler.get_job(_job_id(schedule_id))
    if job:
        scheduler.remove_job(_job_id(schedule_id))


def load_all_schedules() -> None:
    db = SessionLocal()
    try:
        for schedule in db.query(models.Schedule).filter(models.Schedule.enabled == True).all():  # noqa: E712
            try:
                sync_schedule(schedule)
            except Exception:
                continue
        db.commit()
    finally:
        db.close()

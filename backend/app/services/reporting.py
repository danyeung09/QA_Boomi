from datetime import datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from app import models

_FAILED_EXECUTION_STATUSES = ["ERROR", "ABORTED", "FAILURE", "FAILED"]


def get_summary(db: Session) -> dict:
    now = datetime.utcnow()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_ago = now - timedelta(days=7)
    day_ago = now - timedelta(hours=24)

    total_runs_today = (
        db.query(func.count(models.TestRun.id))
        .filter(models.TestRun.started_at >= today_start)
        .scalar()
        or 0
    )

    week_runs = db.query(models.TestRun).filter(models.TestRun.started_at >= week_ago).all()
    pass_rate_7d = (
        round(100 * sum(1 for r in week_runs if r.status == models.RunStatus.PASS) / len(week_runs), 1)
        if week_runs
        else 0.0
    )

    failed_executions_24h = (
        db.query(func.count(models.ExecutionRecord.id))
        .filter(
            # When it ran, not when it was synced; synced_at only if Boomi gave no time.
            func.coalesce(models.ExecutionRecord.started_at, models.ExecutionRecord.synced_at)
            >= day_ago,
            models.ExecutionRecord.status.in_(_FAILED_EXECUTION_STATUSES),
        )
        .scalar()
        or 0
    )

    active_schedules = (
        db.query(func.count(models.Schedule.id)).filter(models.Schedule.enabled == True).scalar()  # noqa: E712
        or 0
    )

    return {
        "total_runs_today": total_runs_today,
        "pass_rate_7d": pass_rate_7d,
        "failed_executions_24h": failed_executions_24h,
        "active_schedules": active_schedules,
    }


def get_trend(db: Session, days: int = 14) -> list[dict]:
    since = datetime.utcnow() - timedelta(days=days)
    runs = db.query(models.TestRun).filter(models.TestRun.started_at >= since).all()

    buckets: dict[str, list[models.TestRun]] = {}
    for run in runs:
        key = run.started_at.strftime("%Y-%m-%d")
        buckets.setdefault(key, []).append(run)

    points = []
    for i in range(days, -1, -1):
        day = (datetime.utcnow() - timedelta(days=i)).strftime("%Y-%m-%d")
        day_runs = buckets.get(day, [])
        pass_rate = (
            round(100 * sum(1 for r in day_runs if r.status == models.RunStatus.PASS) / len(day_runs), 1)
            if day_runs
            else 0.0
        )
        points.append({"date": day, "pass_rate": pass_rate, "total_runs": len(day_runs)})

    return points

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db
from app.scheduler import build_cron_trigger, sync_schedule, unschedule

router = APIRouter(prefix="/schedules", tags=["schedules"])


def _check_cron(expression: str) -> None:
    try:
        build_cron_trigger(expression)
    except ValueError as exc:
        raise HTTPException(400, f"Invalid cron expression: {exc}") from exc


@router.get("", response_model=list[schemas.ScheduleOut])
def list_schedules(db: Session = Depends(get_db)):
    return db.query(models.Schedule).order_by(models.Schedule.id).all()


@router.post("", response_model=schemas.ScheduleOut, status_code=201)
def create_schedule(payload: schemas.ScheduleCreate, db: Session = Depends(get_db)):
    suite = db.get(models.TestSuite, payload.suite_id)
    if not suite:
        raise HTTPException(404, "Test suite not found")
    _check_cron(payload.cron_expression)

    schedule = models.Schedule(**payload.model_dump())
    db.add(schedule)
    db.commit()
    db.refresh(schedule)

    sync_schedule(schedule)
    db.commit()
    db.refresh(schedule)
    return schedule


@router.put("/{schedule_id}", response_model=schemas.ScheduleOut)
def update_schedule(
    schedule_id: int, payload: schemas.ScheduleUpdate, db: Session = Depends(get_db)
):
    schedule = db.get(models.Schedule, schedule_id)
    if not schedule:
        raise HTTPException(404, "Schedule not found")

    # Reject a bad expression before changing anything, so the schedule keeps
    # running as it was. Disabling is always allowed.
    changes = payload.model_dump(exclude_none=True)
    if "cron_expression" in changes or changes.get("enabled", schedule.enabled):
        _check_cron(changes.get("cron_expression", schedule.cron_expression))

    for field, value in changes.items():
        setattr(schedule, field, value)
    db.commit()

    sync_schedule(schedule)
    db.commit()
    db.refresh(schedule)
    return schedule


@router.delete("/{schedule_id}", status_code=204)
def delete_schedule(schedule_id: int, db: Session = Depends(get_db)):
    schedule = db.get(models.Schedule, schedule_id)
    if not schedule:
        raise HTTPException(404, "Schedule not found")
    unschedule(schedule_id)
    db.delete(schedule)
    db.commit()

import csv
import io

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload

from app import models, schemas
from app.database import get_db

router = APIRouter(prefix="/test-runs", tags=["test-runs"])


@router.get("", response_model=list[schemas.TestRunOut])
def list_runs(
    suite_id: int | None = None,
    status: models.RunStatus | None = None,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    query = db.query(models.TestRun)
    if suite_id is not None:
        query = query.filter(models.TestRun.suite_id == suite_id)
    if status is not None:
        query = query.filter(models.TestRun.status == status)
    return query.order_by(models.TestRun.started_at.desc()).limit(limit).all()


@router.get("/{run_id}", response_model=schemas.TestRunDetailOut)
def get_run(run_id: int, db: Session = Depends(get_db)):
    run = (
        db.query(models.TestRun)
        .options(joinedload(models.TestRun.results).joinedload(models.TestResult.case))
        .filter(models.TestRun.id == run_id)
        .first()
    )
    if not run:
        raise HTTPException(404, "Test run not found")
    return run


@router.get("/{run_id}/export.csv")
def export_run_csv(run_id: int, db: Session = Depends(get_db)):
    run = (
        db.query(models.TestRun)
        .options(joinedload(models.TestRun.results).joinedload(models.TestResult.case))
        .filter(models.TestRun.id == run_id)
        .first()
    )
    if not run:
        raise HTTPException(404, "Test run not found")

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["case_name", "status", "response_code", "response_time_ms", "error_message"])
    for result in run.results:
        writer.writerow(
            [
                result.case.name,
                result.status.value,
                result.response_code,
                result.response_time_ms,
                result.error_message,
            ]
        )
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=run_{run_id}.csv"},
    )

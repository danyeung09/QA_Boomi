from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db
from app.services.execution_sync import sync_environment_executions

router = APIRouter(prefix="/executions", tags=["executions"])


@router.get("", response_model=list[schemas.ExecutionRecordOut])
def list_executions(
    environment_id: int | None = None,
    status: str | None = None,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    query = db.query(models.ExecutionRecord)
    if environment_id is not None:
        query = query.filter(models.ExecutionRecord.environment_id == environment_id)
    if status is not None:
        query = query.filter(models.ExecutionRecord.status == status)
    # Newest first; id breaks ties so that pages never overlap.
    return (
        query.order_by(
            models.ExecutionRecord.started_at.desc().nulls_last(), models.ExecutionRecord.id.desc()
        )
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.post("/sync", response_model=schemas.SyncResult)
def sync_executions(environment_id: int, db: Session = Depends(get_db)):
    environment = db.get(models.Environment, environment_id)
    if not environment:
        raise HTTPException(404, "Environment not found")

    try:
        synced_count = sync_environment_executions(db, environment)
    except RuntimeError as exc:
        return schemas.SyncResult(success=False, message=str(exc))

    return schemas.SyncResult(
        success=True, message=f"Synced {synced_count} execution record(s).", synced_count=synced_count
    )

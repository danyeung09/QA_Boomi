from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app import models
from app.boomi_client import BoomiClient, BoomiClientError
from app.security import decrypt_secret


# Statuses of executions that have not ended, so have no finish time yet.
_UNFINISHED_STATUSES = {"ENQUEUED", "STARTED", "INPROCESS"}


def _parse_boomi_datetime(value: str | None) -> datetime | None:
    """Parse an ISO 8601 timestamp (with or without milliseconds) to naive UTC."""
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def _parse_duration(value) -> timedelta | None:
    """Parse executionDuration: milliseconds, as 3832 or wrapped as ["Long", 3832]."""
    if isinstance(value, list):
        value = value[-1] if value else None
    try:
        return timedelta(milliseconds=int(value))
    except (TypeError, ValueError, OverflowError):
        return None


def _finished_at(record: dict, started_at: datetime | None) -> datetime | None:
    duration = _parse_duration(record.get("executionDuration"))
    if started_at is None or duration is None or record.get("status") in _UNFINISHED_STATUSES:
        return None
    return started_at + duration


def sync_environment_executions(db: Session, environment: models.Environment) -> int:
    token = decrypt_secret(environment.encrypted_token) if environment.encrypted_token else ""
    client = BoomiClient(environment.base_url, environment.account_id, environment.username, token)

    try:
        records = client.query_execution_records()
    except BoomiClientError as exc:
        raise RuntimeError(str(exc)) from exc

    # Keyed by ID because a record may repeat across pages; the last one wins.
    by_id: dict[str, dict] = {}
    for record in records:
        execution_id = record.get("executionId") or record.get("id")
        if execution_id:
            by_id[execution_id] = record

    for execution_id, record in by_id.items():
        existing = (
            db.query(models.ExecutionRecord)
            .filter(models.ExecutionRecord.boomi_execution_id == execution_id)
            .first()
        )
        target = existing or models.ExecutionRecord(
            boomi_execution_id=execution_id, environment_id=environment.id
        )
        target.process_name = record.get("processName") or ""
        target.atom_name = record.get("atomName") or ""
        target.status = record.get("status") or ""
        target.started_at = _parse_boomi_datetime(record.get("executionTime"))
        target.finished_at = _finished_at(record, target.started_at)
        target.error_message = record.get("message") or ""
        target.synced_at = datetime.utcnow()

        if not existing:
            db.add(target)

    db.commit()
    return len(by_id)

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import models, schemas
from app.boomi_client import BoomiClient
from app.database import get_db
from app.security import decrypt_secret, encrypt_secret

router = APIRouter(prefix="/environments", tags=["environments"])


@router.get("", response_model=list[schemas.EnvironmentOut])
def list_environments(db: Session = Depends(get_db)):
    return db.query(models.Environment).order_by(models.Environment.id).all()


@router.post("", response_model=schemas.EnvironmentOut, status_code=201)
def create_environment(payload: schemas.EnvironmentCreate, db: Session = Depends(get_db)):
    env = models.Environment(
        name=payload.name,
        account_id=payload.account_id,
        username=payload.username,
        base_url=payload.base_url,
        encrypted_token=encrypt_secret(payload.token) if payload.token else "",
    )
    db.add(env)
    db.commit()
    db.refresh(env)
    return env


@router.get("/{env_id}", response_model=schemas.EnvironmentOut)
def get_environment(env_id: int, db: Session = Depends(get_db)):
    env = db.get(models.Environment, env_id)
    if not env:
        raise HTTPException(404, "Environment not found")
    return env


@router.put("/{env_id}", response_model=schemas.EnvironmentOut)
def update_environment(
    env_id: int, payload: schemas.EnvironmentUpdate, db: Session = Depends(get_db)
):
    env = db.get(models.Environment, env_id)
    if not env:
        raise HTTPException(404, "Environment not found")

    data = payload.model_dump(exclude_none=True)
    token = data.pop("token", None)
    # Otherwise the saved token could be captured by pointing the URL at another
    # server and testing the connection.
    new_url = data.get("base_url", env.base_url)
    if new_url.rstrip("/") != env.base_url.rstrip("/") and env.encrypted_token and not token:
        raise HTTPException(400, "Enter the token again to change the base URL.")
    for field, value in data.items():
        setattr(env, field, value)
    if token:
        env.encrypted_token = encrypt_secret(token)

    db.commit()
    db.refresh(env)
    return env


@router.delete("/{env_id}", status_code=204)
def delete_environment(env_id: int, db: Session = Depends(get_db)):
    env = db.get(models.Environment, env_id)
    if not env:
        raise HTTPException(404, "Environment not found")
    # Execution records mean nothing without their environment, and SQLite could
    # reuse its ID, which would attach them to a different environment.
    db.query(models.ExecutionRecord).filter(
        models.ExecutionRecord.environment_id == env_id
    ).delete(synchronize_session=False)
    db.delete(env)
    db.commit()


def _client_for(env: models.Environment) -> BoomiClient:
    token = decrypt_secret(env.encrypted_token) if env.encrypted_token else ""
    return BoomiClient(env.base_url, env.account_id, env.username, token)


@router.post("/{env_id}/test-connection", response_model=schemas.ConnectionTestResult)
def test_connection(env_id: int, db: Session = Depends(get_db)):
    env = db.get(models.Environment, env_id)
    if not env:
        raise HTTPException(404, "Environment not found")

    success, message = _client_for(env).test_connection()
    return schemas.ConnectionTestResult(success=success, message=message)

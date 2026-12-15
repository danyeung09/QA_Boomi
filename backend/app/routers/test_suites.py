from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db
from app.services.suite_execution import execute_suite

router = APIRouter(prefix="/test-suites", tags=["test-suites"])


@router.get("", response_model=list[schemas.TestSuiteOut])
def list_suites(db: Session = Depends(get_db)):
    return db.query(models.TestSuite).order_by(models.TestSuite.id).all()


@router.post("", response_model=schemas.TestSuiteOut, status_code=201)
def create_suite(payload: schemas.TestSuiteCreate, db: Session = Depends(get_db)):
    suite = models.TestSuite(**payload.model_dump())
    db.add(suite)
    db.commit()
    db.refresh(suite)
    return suite


@router.get("/{suite_id}", response_model=schemas.TestSuiteDetailOut)
def get_suite(suite_id: int, db: Session = Depends(get_db)):
    suite = db.get(models.TestSuite, suite_id)
    if not suite:
        raise HTTPException(404, "Test suite not found")
    return suite


@router.put("/{suite_id}", response_model=schemas.TestSuiteOut)
def update_suite(suite_id: int, payload: schemas.TestSuiteUpdate, db: Session = Depends(get_db)):
    suite = db.get(models.TestSuite, suite_id)
    if not suite:
        raise HTTPException(404, "Test suite not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(suite, field, value)
    db.commit()
    db.refresh(suite)
    return suite


@router.delete("/{suite_id}", status_code=204)
def delete_suite(suite_id: int, db: Session = Depends(get_db)):
    suite = db.get(models.TestSuite, suite_id)
    if not suite:
        raise HTTPException(404, "Test suite not found")
    db.delete(suite)
    db.commit()


# ---- Test Cases (nested under a suite) ----
def _get_case(db: Session, suite_id: int, case_id: int) -> models.TestCase:
    case = db.get(models.TestCase, case_id)
    if not case or case.suite_id != suite_id or case.deleted_at:
        raise HTTPException(404, "Test case not found")
    return case


@router.post("/{suite_id}/test-cases", response_model=schemas.TestCaseOut, status_code=201)
def create_test_case(
    suite_id: int, payload: schemas.TestCaseCreate, db: Session = Depends(get_db)
):
    suite = db.get(models.TestSuite, suite_id)
    if not suite:
        raise HTTPException(404, "Test suite not found")
    case = models.TestCase(suite_id=suite_id, **payload.model_dump())
    db.add(case)
    db.commit()
    db.refresh(case)
    return case


@router.put("/{suite_id}/test-cases/{case_id}", response_model=schemas.TestCaseOut)
def update_test_case(
    suite_id: int, case_id: int, payload: schemas.TestCaseUpdate, db: Session = Depends(get_db)
):
    case = _get_case(db, suite_id, case_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(case, field, value)
    db.commit()
    db.refresh(case)
    return case


@router.delete("/{suite_id}/test-cases/{case_id}", status_code=204)
def delete_test_case(suite_id: int, case_id: int, db: Session = Depends(get_db)):
    case = _get_case(db, suite_id, case_id)
    # Keep the row for past results, but not the request, which may hold credentials.
    case.deleted_at = datetime.utcnow()
    case.headers_json = "{}"
    case.body_json = ""
    db.commit()


# ---- Run ----
@router.post("/{suite_id}/run", response_model=schemas.TestRunDetailOut)
def run_suite(suite_id: int, db: Session = Depends(get_db)):
    run = execute_suite(db, suite_id, models.TriggerType.MANUAL)
    if not run:
        raise HTTPException(404, "Test suite not found")
    return run

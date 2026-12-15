import logging
from datetime import datetime

from sqlalchemy.orm import Session, joinedload

from app import models
from app.services.test_runner import run_test_case

logger = logging.getLogger(__name__)

_SEVERITY = {models.RunStatus.PASS: 0, models.RunStatus.FAIL: 1, models.RunStatus.ERROR: 2}


def execute_suite(db: Session, suite_id: int, trigger: models.TriggerType) -> models.TestRun | None:
    suite = (
        db.query(models.TestSuite)
        .options(joinedload(models.TestSuite.test_cases))
        .filter(models.TestSuite.id == suite_id)
        .first()
    )
    if not suite:
        return None

    run = models.TestRun(suite_id=suite_id, trigger=trigger, status=models.RunStatus.RUNNING)
    db.add(run)
    db.commit()
    db.refresh(run)

    # An empty suite verified nothing, so it must not count as a pass.
    overall_status = models.RunStatus.PASS if suite.test_cases else models.RunStatus.ERROR
    for case in suite.test_cases:
        try:
            result = run_test_case(case)
        except Exception as exc:  # one broken case must not abort the whole run
            logger.exception("Test case %s raised unexpectedly", case.id)
            result = models.TestResult(
                case_id=case.id,
                status=models.RunStatus.ERROR,
                error_message=f"Unexpected error: {type(exc).__name__}: {exc}",
            )
        result.run_id = run.id
        db.add(result)
        if _SEVERITY[result.status] > _SEVERITY[overall_status]:
            overall_status = result.status

    run.status = overall_status
    run.finished_at = datetime.utcnow()
    db.commit()
    db.refresh(run)
    return run

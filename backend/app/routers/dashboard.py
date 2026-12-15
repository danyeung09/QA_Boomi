from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import schemas
from app.database import get_db
from app.services.reporting import get_summary, get_trend

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=schemas.DashboardSummary)
def dashboard_summary(db: Session = Depends(get_db)):
    return get_summary(db)


@router.get("/trend", response_model=list[schemas.TrendPoint])
def dashboard_trend(days: int = 14, db: Session = Depends(get_db)):
    return get_trend(db, days)

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import auth
from app.config import get_settings
from app.database import init_db
from app.routers import dashboard, environments, executions, mock, schedules, test_runs, test_suites
from app.scheduler import load_all_schedules, scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    scheduler.start()
    load_all_schedules()
    yield
    scheduler.shutdown(wait=False)


app = FastAPI(title="QA Boomi - Integration QA Harness", lifespan=lifespan)

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

protected = [Depends(auth.require_access)]
app.include_router(auth.router)
app.include_router(environments.router, dependencies=protected)
app.include_router(test_suites.router, dependencies=protected)
app.include_router(test_runs.router, dependencies=protected)
app.include_router(executions.router, dependencies=protected)
app.include_router(schedules.router, dependencies=protected)
app.include_router(dashboard.router, dependencies=protected)
# Open on purpose: test cases call it like any external API, and it holds no data.
app.include_router(mock.router)


@app.get("/health")
def health():
    return {"status": "ok"}

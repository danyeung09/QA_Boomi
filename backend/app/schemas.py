from datetime import datetime, timezone
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict

from app.models import RunStatus, TriggerType
from app.services.case_validation import parse_assertions, parse_headers


def _valid_headers(text: str) -> str:
    parse_headers(text)
    return text


def _valid_assertions(text: str) -> str:
    parse_assertions(text)
    return text


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


# The database stores naive UTC. Responses must carry the offset, because browsers
# read a timestamp without one as local time.
UtcDatetime = Annotated[datetime, AfterValidator(_as_utc)]
HeadersJson = Annotated[str, AfterValidator(_valid_headers)]
AssertionsJson = Annotated[str, AfterValidator(_valid_assertions)]


# ---- Environment ----
class EnvironmentCreate(BaseModel):
    name: str
    account_id: str = ""
    username: str = ""
    token: str = ""
    base_url: str = "https://api.boomi.com/api/rest/v1"


class EnvironmentUpdate(BaseModel):
    name: str | None = None
    account_id: str | None = None
    username: str | None = None
    token: str | None = None
    base_url: str | None = None


class EnvironmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    account_id: str
    username: str
    base_url: str
    created_at: UtcDatetime


class ConnectionTestResult(BaseModel):
    success: bool
    message: str


# ---- Test Case ----
class TestCaseCreate(BaseModel):
    name: str
    order: int = 0
    method: str = "GET"
    url_template: str
    headers_json: HeadersJson = "{}"
    body_json: str = ""
    assertions_json: AssertionsJson = "[]"


class TestCaseUpdate(BaseModel):
    name: str | None = None
    order: int | None = None
    method: str | None = None
    url_template: str | None = None
    headers_json: HeadersJson | None = None
    body_json: str | None = None
    assertions_json: AssertionsJson | None = None


class TestCaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    suite_id: int
    name: str
    order: int
    method: str
    url_template: str
    headers_json: str
    body_json: str
    assertions_json: str


# ---- Test Suite ----
class TestSuiteCreate(BaseModel):
    name: str
    description: str = ""
    environment_id: int | None = None


class TestSuiteUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    environment_id: int | None = None


class TestSuiteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    environment_id: int | None
    created_at: UtcDatetime


class TestSuiteDetailOut(TestSuiteOut):
    test_cases: list[TestCaseOut] = []


# ---- Test Run / Result ----
class TestResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    case_id: int
    case_name: str
    status: RunStatus
    response_code: int | None
    response_time_ms: int | None
    error_message: str
    response_snippet: str


class TestRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    suite_id: int
    trigger: TriggerType
    status: RunStatus
    started_at: UtcDatetime
    finished_at: UtcDatetime | None


class TestRunDetailOut(TestRunOut):
    results: list[TestResultOut] = []


# ---- Schedule ----
class ScheduleCreate(BaseModel):
    suite_id: int
    cron_expression: str
    enabled: bool = True


class ScheduleUpdate(BaseModel):
    cron_expression: str | None = None
    enabled: bool | None = None


class ScheduleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    suite_id: int
    cron_expression: str
    enabled: bool
    last_run_at: UtcDatetime | None
    next_run_at: UtcDatetime | None


# ---- Execution Record ----
class ExecutionRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    boomi_execution_id: str
    process_name: str
    atom_name: str
    status: str
    started_at: UtcDatetime | None
    finished_at: UtcDatetime | None
    error_message: str
    environment_id: int


class SyncResult(BaseModel):
    success: bool
    message: str
    synced_count: int = 0


# ---- Dashboard ----
class DashboardSummary(BaseModel):
    total_runs_today: int
    pass_rate_7d: float
    failed_executions_24h: int
    active_schedules: int


class TrendPoint(BaseModel):
    date: str
    pass_rate: float
    total_runs: int

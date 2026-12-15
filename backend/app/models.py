import enum
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class RunStatus(str, enum.Enum):
    PASS = "pass"
    FAIL = "fail"
    ERROR = "error"
    RUNNING = "running"


class TriggerType(str, enum.Enum):
    MANUAL = "manual"
    SCHEDULE = "schedule"


class Environment(Base):
    __tablename__ = "environments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    account_id: Mapped[str] = mapped_column(String(120), default="")
    username: Mapped[str] = mapped_column(String(255), default="")
    encrypted_token: Mapped[str] = mapped_column(Text, default="")
    base_url: Mapped[str] = mapped_column(
        String(255), default="https://api.boomi.com/api/rest/v1"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # No delete cascade: deleting an environment detaches its suites
    # (environment_id becomes NULL) so their cases and run history survive.
    test_suites: Mapped[list["TestSuite"]] = relationship(back_populates="environment")


class TestSuite(Base):
    __tablename__ = "test_suites"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    environment_id: Mapped[int | None] = mapped_column(
        ForeignKey("environments.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    environment: Mapped[Environment | None] = relationship(back_populates="test_suites")
    # Includes deleted cases, so that deleting the suite removes them too.
    all_cases: Mapped[list["TestCase"]] = relationship(
        back_populates="suite", cascade="all, delete-orphan"
    )
    test_cases: Mapped[list["TestCase"]] = relationship(
        primaryjoin="and_(TestSuite.id == TestCase.suite_id, TestCase.deleted_at.is_(None))",
        order_by="TestCase.order",
        viewonly=True,
    )
    test_runs: Mapped[list["TestRun"]] = relationship(
        back_populates="suite", cascade="all, delete-orphan"
    )
    schedules: Mapped[list["Schedule"]] = relationship(
        back_populates="suite", cascade="all, delete-orphan"
    )


class TestCase(Base):
    __tablename__ = "test_cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    suite_id: Mapped[int] = mapped_column(ForeignKey("test_suites.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    order: Mapped[int] = mapped_column(Integer, default=0)
    method: Mapped[str] = mapped_column(String(10), default="GET")
    url_template: Mapped[str] = mapped_column(Text, nullable=False)
    headers_json: Mapped[str] = mapped_column(Text, default="{}")
    body_json: Mapped[str] = mapped_column(Text, default="")
    assertions_json: Mapped[str] = mapped_column(Text, default="[]")
    # Set when deleted. The row stays so that past results keep their case.
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    suite: Mapped[TestSuite] = relationship(back_populates="all_cases")
    results: Mapped[list["TestResult"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )


class TestRun(Base):
    __tablename__ = "test_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    suite_id: Mapped[int] = mapped_column(ForeignKey("test_suites.id"), nullable=False)
    trigger: Mapped[TriggerType] = mapped_column(
        Enum(TriggerType), default=TriggerType.MANUAL
    )
    status: Mapped[RunStatus] = mapped_column(Enum(RunStatus), default=RunStatus.RUNNING)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    suite: Mapped[TestSuite] = relationship(back_populates="test_runs")
    results: Mapped[list["TestResult"]] = relationship(
        back_populates="run", cascade="all, delete-orphan", order_by="TestResult.id"
    )


class TestResult(Base):
    __tablename__ = "test_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("test_runs.id"), nullable=False)
    case_id: Mapped[int] = mapped_column(ForeignKey("test_cases.id"), nullable=False)
    status: Mapped[RunStatus] = mapped_column(Enum(RunStatus), default=RunStatus.ERROR)
    response_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    response_time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_message: Mapped[str] = mapped_column(Text, default="")
    response_snippet: Mapped[str] = mapped_column(Text, default="")

    run: Mapped[TestRun] = relationship(back_populates="results")
    case: Mapped[TestCase] = relationship(back_populates="results")

    @property
    def case_name(self) -> str:
        return self.case.name


class ExecutionRecord(Base):
    __tablename__ = "execution_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    boomi_execution_id: Mapped[str] = mapped_column(String(120), unique=True)
    process_name: Mapped[str] = mapped_column(String(255), default="")
    atom_name: Mapped[str] = mapped_column(String(255), default="")
    status: Mapped[str] = mapped_column(String(50), default="")
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    error_message: Mapped[str] = mapped_column(Text, default="")
    environment_id: Mapped[int] = mapped_column(ForeignKey("environments.id"))
    synced_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Schedule(Base):
    __tablename__ = "schedules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    suite_id: Mapped[int] = mapped_column(ForeignKey("test_suites.id"), nullable=False)
    cron_expression: Mapped[str] = mapped_column(String(120), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    suite: Mapped[TestSuite] = relationship(back_populates="schedules")

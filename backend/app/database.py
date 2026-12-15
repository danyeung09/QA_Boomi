from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import get_settings

settings = get_settings()

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def init_db(bind=engine) -> None:
    """Create missing tables, and add columns introduced after a database was created.

    create_all() never alters existing tables, so later columns are added here.
    """
    from app import models

    Base.metadata.create_all(bind=bind)

    column = models.TestCase.__table__.c.deleted_at
    existing = {c["name"] for c in inspect(bind).get_columns("test_cases")}
    if column.name not in existing:
        column_type = column.type.compile(dialect=bind.dialect)
        with bind.begin() as connection:
            connection.execute(text(f"ALTER TABLE test_cases ADD COLUMN {column.name} {column_type}"))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

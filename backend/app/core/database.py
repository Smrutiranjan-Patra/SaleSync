from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

_engine_options: dict = {"pool_pre_ping": True, "pool_recycle": 3600}
if settings.database_url.startswith("mysql"):
    # READ COMMITTED + explicit row locks (SELECT ... FOR UPDATE) for stock changes.
    _engine_options["isolation_level"] = "READ COMMITTED"

engine = create_engine(settings.database_url, **_engine_options)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    """One session per request. Anything not committed is rolled back on close."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

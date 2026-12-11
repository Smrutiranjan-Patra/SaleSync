from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings



def engine_options(url: str | None = None) -> dict:
    """Engine settings shared by the app, migrations and the startup DB check."""
    url = url or settings.database_url
    # Recycle connections before cloud MySQL idle timeouts close them.
    options: dict = {"pool_pre_ping": True, "pool_recycle": 280}
    if url.startswith("mysql"):
        # READ COMMITTED + explicit row locks (SELECT ... FOR UPDATE) for stock changes.
        options["isolation_level"] = "READ COMMITTED"
        if settings.db_ssl_ca:
            options["connect_args"] = {"ssl": {"ca": settings.db_ssl_ca}}
        elif settings.db_ssl:
            # Encrypted, without verifying the server certificate.
            options["connect_args"] = {"ssl": {"check_hostname": False}}
    return options


engine = create_engine(settings.database_url, **engine_options())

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

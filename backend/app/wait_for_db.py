"""Block until MySQL accepts connections (the container can report healthy
while its first-start initialisation is still running)."""

import sys
import time

from sqlalchemy import create_engine, text

from app.core.config import settings
from app.core.database import engine_options


def wait(timeout: int = 120) -> None:
    engine = create_engine(settings.database_url, **engine_options())
    deadline = time.monotonic() + timeout
    while True:
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            print("Database is ready.")
            return
        except Exception as exc:
            if time.monotonic() > deadline:
                print(f"Database not reachable after {timeout}s: {exc}", file=sys.stderr)
                sys.exit(1)
            print("Waiting for database...")
            time.sleep(2)


if __name__ == "__main__":
    wait()

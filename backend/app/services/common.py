from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.core.deps import Pagination


def paginate(db: Session, stmt: Select, params: Pagination) -> tuple[list[Any], int]:
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    items = db.scalars(stmt.offset(params.offset).limit(params.page_size)).unique().all()
    return list(items), total


def like(term: str) -> str:
    escaped = term.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"

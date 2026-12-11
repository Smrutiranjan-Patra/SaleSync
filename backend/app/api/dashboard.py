from fastapi import APIRouter

from app.core.deps import CurrentUser, DbSession
from app.schemas import DashboardOut
from app.services.dashboard_service import get_dashboard

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardOut)
def dashboard(db: DbSession, user: CurrentUser):
    return get_dashboard(db, user)

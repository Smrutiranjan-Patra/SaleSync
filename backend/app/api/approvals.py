from fastapi import APIRouter, BackgroundTasks
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.deps import DbSession, ManagerOrAdmin, PageParams
from app.models import Approval, ApprovalStatus, EmailLog, Order
from app.schemas import ApproveRequest, EmailLogOut, OrderDetail, OrderSummary, Page, RejectRequest
from app.services import email_service, order_service
from app.services.common import paginate

router = APIRouter(tags=["approvals"])


@router.get("/approvals", response_model=Page[OrderSummary])
def list_approvals(
    db: DbSession,
    _: ManagerOrAdmin,
    params: PageParams,
    status: ApprovalStatus = ApprovalStatus.PENDING,
):
    stmt = (
        select(Order)
        .join(Order.approval)
        .where(Approval.status == status)
        .options(*order_service.ORDER_LOAD_OPTIONS)
        .order_by(
            Approval.requested_at.asc() if status == ApprovalStatus.PENDING else Approval.decided_at.desc()
        )
    )
    items, total = paginate(db, stmt, params)
    return Page(
        items=[OrderSummary.from_order(o) for o in items],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.post("/approvals/{order_id}/approve", response_model=OrderDetail)
def approve(order_id: int, data: ApproveRequest, db: DbSession, manager: ManagerOrAdmin, background: BackgroundTasks):
    order = order_service.approve_order(db, order_id, manager, data.comment)
    background.add_task(email_service.notify_decision, order.id)
    return OrderDetail.from_order(order)


@router.post("/approvals/{order_id}/reject", response_model=OrderDetail)
def reject(order_id: int, data: RejectRequest, db: DbSession, manager: ManagerOrAdmin, background: BackgroundTasks):
    order = order_service.reject_order(db, order_id, manager, data.comment)
    background.add_task(email_service.notify_decision, order.id)
    return OrderDetail.from_order(order)


@router.get("/emails", response_model=Page[EmailLogOut], tags=["notifications"])
def list_emails(db: DbSession, _: ManagerOrAdmin, params: PageParams, order_id: int | None = None):
    """Audit log of every notification email and whether it was delivered."""
    stmt = select(EmailLog).order_by(EmailLog.created_at.desc(), EmailLog.id.desc())
    if order_id:
        stmt = stmt.where(EmailLog.order_id == order_id)
    items, total = paginate(db, stmt, params)
    return Page(items=items, total=total, page=params.page, page_size=params.page_size)

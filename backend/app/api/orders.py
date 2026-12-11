from fastapi import APIRouter, BackgroundTasks, status

from app.core.deps import CurrentUser, DbSession, PageParams
from app.models import OrderStatus
from app.schemas import OrderCreate, OrderDetail, OrderSummary, Page
from app.services import email_service, order_service
from app.services.common import paginate

router = APIRouter(prefix="/orders", tags=["orders"])


@router.get("", response_model=Page[OrderSummary])
def list_orders(
    db: DbSession,
    user: CurrentUser,
    params: PageParams,
    status: OrderStatus | None = None,
    search: str | None = None,
    customer_id: int | None = None,
    mine: bool = False,
):
    """Sales users only ever see their own orders."""
    stmt = order_service.list_orders_query(user, status, search, customer_id, mine)
    items, total = paginate(db, stmt, params)
    return Page(
        items=[OrderSummary.from_order(o) for o in items],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.get("/{order_id}", response_model=OrderDetail)
def get_order(order_id: int, db: DbSession, user: CurrentUser):
    return OrderDetail.from_order(order_service.get_order(db, order_id, user))


@router.post("", response_model=OrderDetail, status_code=status.HTTP_201_CREATED)
def create_order(data: OrderCreate, db: DbSession, user: CurrentUser, background: BackgroundTasks):
    """Validates the customer, products and stock, then either completes the order
    immediately or, above the approval threshold, reserves stock and asks managers."""
    order = order_service.create_order(db, data, user)
    if order.status == OrderStatus.PENDING_APPROVAL:
        background.add_task(email_service.notify_approval_required, order.id)
    return OrderDetail.from_order(order_service.get_order(db, order.id, user))


@router.post("/{order_id}/cancel", response_model=OrderDetail)
def cancel_order(order_id: int, db: DbSession, user: CurrentUser):
    return OrderDetail.from_order(order_service.cancel_order(db, order_id, user))

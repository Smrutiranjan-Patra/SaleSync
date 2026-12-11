"""Sales order business logic and the approval workflow.

Order lifecycle:

    create ──total <= threshold──▶ COMPLETED          (stock deducted)
       │
       └──total >  threshold──▶ PENDING_APPROVAL      (stock reserved, managers emailed)
                                   ├─ approve ─▶ COMPLETED  (reservation -> deduction)
                                   ├─ reject  ─▶ REJECTED   (reservation released)
                                   └─ cancel  ─▶ CANCELLED  (reservation released)

Each transition runs in a single transaction. The order row and the product
rows are locked with SELECT ... FOR UPDATE, so two requests can never sell the
same units or decide the same order twice.
"""

import secrets
from decimal import Decimal

from sqlalchemy import Select, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.errors import BadRequest, Conflict, Forbidden, NotFound
from app.models import (
    Approval,
    ApprovalStatus,
    Customer,
    MovementType,
    Order,
    OrderItem,
    OrderStatus,
    Role,
    User,
    utc_now,
)
from app.schemas import OrderCreate
from app.services.common import like
from app.services.inventory_service import lock_products, record_movement

TWO_PLACES = Decimal("0.01")

ORDER_LOAD_OPTIONS = (
    selectinload(Order.customer),
    selectinload(Order.created_by),
    selectinload(Order.items).selectinload(OrderItem.product),
    selectinload(Order.approval).selectinload(Approval.decided_by),
)


def _new_order_number() -> str:
    return f"SO-{utc_now():%Y%m%d}-{secrets.token_hex(3).upper()}"


def requires_approval(total: Decimal) -> bool:
    return total > settings.approval_threshold


def can_view(order: Order, user: User) -> bool:
    return user.role in (Role.admin, Role.manager) or order.created_by_id == user.id


# ---------- Queries ----------

def get_order(db: Session, order_id: int, user: User) -> Order:
    order = db.scalar(select(Order).where(Order.id == order_id).options(*ORDER_LOAD_OPTIONS))
    if order is None or not can_view(order, user):
        raise NotFound("order_not_found", "Order not found.")
    return order


def list_orders_query(
    user: User,
    status: OrderStatus | None = None,
    search: str | None = None,
    customer_id: int | None = None,
    mine: bool = False,
) -> Select:
    stmt = select(Order).join(Order.customer).options(*ORDER_LOAD_OPTIONS)
    if user.role == Role.sales or mine:
        stmt = stmt.where(Order.created_by_id == user.id)
    if status:
        stmt = stmt.where(Order.status == status)
    if customer_id:
        stmt = stmt.where(Order.customer_id == customer_id)
    if search:
        pattern = like(search)
        stmt = stmt.where(or_(Order.order_number.ilike(pattern), Customer.name.ilike(pattern)))
    return stmt.order_by(Order.created_at.desc(), Order.id.desc())


# ---------- Commands ----------

def create_order(db: Session, data: OrderCreate, user: User) -> Order:
    customer = db.get(Customer, data.customer_id)
    if customer is None or not customer.is_active:
        raise BadRequest("invalid_customer", "Customer not found or inactive.")

    products = lock_products(db, (i.product_id for i in data.items))

    invalid, short = [], []
    for item in data.items:
        product = products.get(item.product_id)
        if product is None or not product.is_active:
            invalid.append({"product_id": item.product_id, "message": "Product not found or inactive"})
        elif item.quantity > product.available_qty:
            short.append(
                {
                    "product_id": product.id,
                    "sku": product.sku,
                    "name": product.name,
                    "requested": item.quantity,
                    "available": product.available_qty,
                }
            )
    if invalid:
        raise BadRequest("invalid_product", "Some products are invalid.", invalid)
    if short:
        names = ", ".join(f"{s['name']} (available {s['available']})" for s in short)
        raise Conflict("insufficient_stock", f"Not enough stock for: {names}.", short)

    order = Order(
        order_number=_new_order_number(),
        customer=customer,
        created_by=user,
        notes=data.notes or None,
        status=OrderStatus.PENDING_APPROVAL,
        total_amount=Decimal("0"),
    )
    total = Decimal("0")
    for item in data.items:
        product = products[item.product_id]
        # Price always comes from the database, never from the client.
        line_total = (product.price * item.quantity).quantize(TWO_PLACES)
        order.items.append(
            OrderItem(product=product, quantity=item.quantity, unit_price=product.price, line_total=line_total)
        )
        total += line_total
    order.total_amount = total

    if requires_approval(total):
        for oi in order.items:
            oi.product.reserved_qty += oi.quantity
        order.approval = Approval(status=ApprovalStatus.PENDING, requested_at=utc_now())
    else:
        _complete(db, order, user)

    db.add(order)
    db.commit()
    return order


def approve_order(db: Session, order_id: int, manager: User, comment: str | None) -> Order:
    order = _lock_pending_order(db, order_id, manager)
    products = lock_products(db, (i.product_id for i in order.items))
    for oi in order.items:
        products[oi.product_id].reserved_qty -= oi.quantity
    _complete(db, order, manager)
    _decide(order, ApprovalStatus.APPROVED, manager, comment)
    db.commit()
    return get_order(db, order_id, manager)


def reject_order(db: Session, order_id: int, manager: User, comment: str) -> Order:
    order = _lock_pending_order(db, order_id, manager)
    _release_reservation(db, order)
    order.status = OrderStatus.REJECTED
    _decide(order, ApprovalStatus.REJECTED, manager, comment)
    db.commit()
    return get_order(db, order_id, manager)


def cancel_order(db: Session, order_id: int, user: User) -> Order:
    order = _lock_order(db, order_id)
    if order.created_by_id != user.id and user.role != Role.admin:
        if not can_view(order, user):
            raise NotFound("order_not_found", "Order not found.")
        raise Forbidden("not_order_owner", "Only the order's creator or an admin can cancel it.")
    if order.status != OrderStatus.PENDING_APPROVAL:
        raise Conflict("invalid_order_state", f"Only orders awaiting approval can be cancelled (status: {order.status.value}).")
    _release_reservation(db, order)
    order.status = OrderStatus.CANCELLED
    if order.approval:
        order.approval.comment = "Cancelled by requester"
    db.commit()
    return get_order(db, order_id, user)


# ---------- Helpers ----------

def _lock_order(db: Session, order_id: int) -> Order:
    order = db.scalar(
        select(Order)
        .where(Order.id == order_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if order is None:
        raise NotFound("order_not_found", "Order not found.")
    return order


def _lock_pending_order(db: Session, order_id: int, manager: User) -> Order:
    order = _lock_order(db, order_id)
    if order.status != OrderStatus.PENDING_APPROVAL or order.approval is None:
        raise Conflict(
            "invalid_order_state",
            f"Order {order.order_number} is not awaiting approval (status: {order.status.value}).",
        )
    if order.created_by_id == manager.id:
        raise Forbidden("self_approval", "You cannot approve or reject an order you created.")
    return order


def _complete(db: Session, order: Order, actor: User) -> None:
    for oi in order.items:
        product = oi.product
        product.stock_qty -= oi.quantity
        record_movement(db, product, MovementType.SALE, -oi.quantity, actor, reference=order.order_number)
    order.status = OrderStatus.COMPLETED
    order.completed_at = utc_now()


def _release_reservation(db: Session, order: Order) -> None:
    products = lock_products(db, (i.product_id for i in order.items))
    for oi in order.items:
        products[oi.product_id].reserved_qty -= oi.quantity


def _decide(order: Order, status: ApprovalStatus, manager: User, comment: str | None) -> None:
    approval = order.approval
    approval.status = status
    approval.decided_by = manager
    approval.decided_at = utc_now()
    approval.comment = comment or None

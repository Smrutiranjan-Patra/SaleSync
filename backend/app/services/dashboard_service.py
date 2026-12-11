from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Approval, ApprovalStatus, Order, OrderStatus, Product, Role, User, utc_now
from app.schemas import DailySales, DashboardOut, LowStockItem, OrderSummary
from app.services.order_service import ORDER_LOAD_OPTIONS


def get_dashboard(db: Session, user: User) -> DashboardOut:
    # Sales users see figures for their own orders; managers and admins see everything.
    mine = user.role == Role.sales
    order_scope = [Order.created_by_id == user.id] if mine else []

    status_counts = {s.value: 0 for s in OrderStatus}
    for status, count in db.execute(
        select(Order.status, func.count()).where(*order_scope).group_by(Order.status)
    ):
        status_counts[status.value] = count

    total_sales = db.scalar(
        select(func.coalesce(func.sum(Order.total_amount), 0)).where(
            Order.status == OrderStatus.COMPLETED, *order_scope
        )
    )

    approval_counts = {s: 0 for s in ApprovalStatus}
    for status, count in db.execute(
        select(Approval.status, func.count()).join(Approval.order).where(*order_scope).group_by(Approval.status)
    ):
        approval_counts[status] = count

    start = utc_now().date() - timedelta(days=6)
    day = func.date(Order.completed_at)
    by_day = {
        (row.day if isinstance(row.day, date) else date.fromisoformat(str(row.day))): row
        for row in db.execute(
            select(day.label("day"), func.count().label("orders"), func.sum(Order.total_amount).label("amount"))
            .where(
                Order.status == OrderStatus.COMPLETED,
                Order.completed_at >= datetime.combine(start, datetime.min.time()),
                *order_scope,
            )
            .group_by(day)
        )
    }
    sales_last_7_days = []
    for offset in range(7):
        d = start + timedelta(days=offset)
        row = by_day.get(d)
        sales_last_7_days.append(
            DailySales(day=d, orders=row.orders if row else 0, amount=row.amount if row else Decimal("0"))
        )

    active = Product.is_active.is_(True)
    inv = db.execute(
        select(
            func.count(),
            func.coalesce(func.sum(Product.stock_qty), 0),
            func.coalesce(func.sum(Product.reserved_qty), 0),
            func.coalesce(func.sum(Product.stock_qty * Product.price), 0),
        ).where(active)
    ).one()

    available = Product.stock_qty - Product.reserved_qty
    low_stock = db.scalars(
        select(Product).where(active, available <= Product.reorder_level).order_by(available, Product.name).limit(10)
    ).all()

    recent = db.scalars(
        select(Order).where(*order_scope).options(*ORDER_LOAD_OPTIONS).order_by(Order.created_at.desc(), Order.id.desc()).limit(6)
    ).all()

    return DashboardOut(
        scope="mine" if mine else "all",
        total_sales=total_sales,
        completed_orders=status_counts[OrderStatus.COMPLETED.value],
        orders_by_status=status_counts,
        pending_approvals=status_counts[OrderStatus.PENDING_APPROVAL.value],
        approvals_approved=approval_counts[ApprovalStatus.APPROVED],
        approvals_rejected=approval_counts[ApprovalStatus.REJECTED],
        sales_last_7_days=sales_last_7_days,
        active_products=inv[0],
        total_units_in_stock=inv[1],
        reserved_units=inv[2],
        inventory_value=inv[3],
        low_stock=[
            LowStockItem(
                id=p.id, sku=p.sku, name=p.name, stock_qty=p.stock_qty, reserved_qty=p.reserved_qty,
                available_qty=p.available_qty, reorder_level=p.reorder_level,
            )
            for p in low_stock
        ],
        recent_orders=[OrderSummary.from_order(o) for o in recent],
        approval_threshold=settings.approval_threshold,
    )

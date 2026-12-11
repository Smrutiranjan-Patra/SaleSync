"""Stock changes. Every change to physical stock writes a stock_movements row."""

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import Conflict, NotFound
from app.models import MovementType, Product, StockMovement, User


def lock_products(db: Session, product_ids: Iterable[int]) -> dict[int, Product]:
    """SELECT ... FOR UPDATE, always in id order so concurrent transactions
    lock rows in the same sequence and cannot deadlock each other."""
    ids = sorted(set(product_ids))
    if not ids:
        return {}
    stmt = (
        select(Product)
        .where(Product.id.in_(ids))
        .order_by(Product.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return {p.id: p for p in db.scalars(stmt)}


def record_movement(
    db: Session,
    product: Product,
    movement_type: MovementType,
    quantity_change: int,
    actor: User | None,
    reference: str | None = None,
    note: str | None = None,
) -> StockMovement:
    movement = StockMovement(
        product=product,
        movement_type=movement_type,
        quantity_change=quantity_change,
        balance_after=product.stock_qty,
        reference=reference,
        note=note,
        created_by=actor,
    )
    db.add(movement)
    return movement


def adjust_stock(db: Session, product_id: int, quantity_change: int, note: str, actor: User) -> Product:
    product = lock_products(db, [product_id]).get(product_id)
    if product is None:
        raise NotFound("product_not_found", "Product not found.")

    new_stock = product.stock_qty + quantity_change
    if new_stock < 0:
        raise Conflict(
            "insufficient_stock",
            f"Cannot remove {-quantity_change} units; only {product.stock_qty} in stock.",
        )
    if new_stock < product.reserved_qty:
        raise Conflict(
            "stock_reserved",
            f"{product.reserved_qty} units are reserved by orders awaiting approval; "
            f"stock cannot go below that.",
        )

    product.stock_qty = new_stock
    record_movement(db, product, MovementType.ADJUSTMENT, quantity_change, actor, note=note)
    db.commit()
    return product

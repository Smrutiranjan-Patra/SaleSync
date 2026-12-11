from fastapi import APIRouter, status
from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import selectinload

from app.core.deps import CurrentUser, DbSession, ManagerOrAdmin, PageParams
from app.core.errors import Conflict, NotFound
from app.models import MovementType, OrderItem, Product, StockMovement
from app.schemas import (
    Message,
    Page,
    ProductCreate,
    ProductOut,
    ProductUpdate,
    StockAdjustment,
    StockMovementOut,
)
from app.services import inventory_service
from app.services.common import like, paginate

router = APIRouter(prefix="/products", tags=["products"])


def _get(db, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None:
        raise NotFound("product_not_found", "Product not found.")
    return product


def _ensure_unique_sku(db, sku: str, exclude_id: int | None = None) -> None:
    stmt = select(Product.id).where(func.upper(Product.sku) == sku.upper())
    if exclude_id:
        stmt = stmt.where(Product.id != exclude_id)
    if db.scalar(stmt):
        raise Conflict("sku_taken", f"SKU {sku} is already used by another product.")


@router.get("", response_model=Page[ProductOut])
def list_products(
    db: DbSession,
    _: CurrentUser,
    params: PageParams,
    search: str | None = None,
    active_only: bool = False,
    low_stock: bool = False,
):
    stmt = select(Product).order_by(Product.name)
    if search:
        p = like(search)
        stmt = stmt.where(or_(Product.name.ilike(p), Product.sku.ilike(p)))
    if active_only:
        stmt = stmt.where(Product.is_active.is_(True))
    if low_stock:
        stmt = stmt.where(Product.stock_qty - Product.reserved_qty <= Product.reorder_level)
    items, total = paginate(db, stmt, params)
    return Page(items=items, total=total, page=params.page, page_size=params.page_size)


@router.get("/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: DbSession, _: CurrentUser):
    return _get(db, product_id)


@router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def create_product(data: ProductCreate, db: DbSession, user: ManagerOrAdmin):
    _ensure_unique_sku(db, data.sku)
    product = Product(**data.model_dump())
    db.add(product)
    if product.stock_qty:
        inventory_service.record_movement(
            db, product, MovementType.INITIAL, product.stock_qty, user, note="Opening stock"
        )
    db.commit()
    return product


@router.patch("/{product_id}", response_model=ProductOut)
def update_product(product_id: int, data: ProductUpdate, db: DbSession, _: ManagerOrAdmin):
    product = _get(db, product_id)
    changes = {k: v for k, v in data.model_dump(exclude_unset=True).items() if v is not None or k == "description"}
    if "sku" in changes:
        _ensure_unique_sku(db, changes["sku"], product.id)
    for field, value in changes.items():
        setattr(product, field, value)
    db.commit()
    db.refresh(product)
    return product


@router.delete("/{product_id}", response_model=Message)
def delete_product(product_id: int, db: DbSession, _: ManagerOrAdmin):
    """Products used in orders are deactivated (history is kept); others are deleted."""
    product = _get(db, product_id)
    if db.scalar(select(exists().where(OrderItem.product_id == product.id))):
        product.is_active = False
        db.commit()
        return Message(message="Product is used in orders, so it was deactivated instead of deleted.")
    db.query(StockMovement).filter(StockMovement.product_id == product.id).delete()
    db.delete(product)
    db.commit()
    return Message(message="Product deleted.")


@router.post("/{product_id}/stock-adjustments", response_model=ProductOut)
def adjust_stock(product_id: int, data: StockAdjustment, db: DbSession, user: ManagerOrAdmin):
    product = inventory_service.adjust_stock(db, product_id, data.quantity_change, data.note, user)
    db.refresh(product)
    return product


@router.get("/{product_id}/movements", response_model=Page[StockMovementOut])
def list_movements(product_id: int, db: DbSession, _: CurrentUser, params: PageParams):
    _get(db, product_id)
    stmt = (
        select(StockMovement)
        .where(StockMovement.product_id == product_id)
        .options(selectinload(StockMovement.created_by))
        .order_by(StockMovement.created_at.desc(), StockMovement.id.desc())
    )
    items, total = paginate(db, stmt, params)
    return Page(
        items=[
            StockMovementOut(
                id=m.id,
                product_id=m.product_id,
                movement_type=m.movement_type,
                quantity_change=m.quantity_change,
                balance_after=m.balance_after,
                reference=m.reference,
                note=m.note,
                created_by_name=m.created_by.full_name if m.created_by else None,
                created_at=m.created_at,
            )
            for m in items
        ],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )

from fastapi import APIRouter, status
from sqlalchemy import exists, func, or_, select

from app.core.deps import CurrentUser, DbSession, ManagerOrAdmin, PageParams
from app.core.errors import Conflict, NotFound
from app.models import Customer, Order
from app.schemas import CustomerCreate, CustomerOut, CustomerUpdate, Message, Page
from app.services.common import like, paginate

router = APIRouter(prefix="/customers", tags=["customers"])


def _get(db, customer_id: int) -> Customer:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise NotFound("customer_not_found", "Customer not found.")
    return customer


def _ensure_unique_email(db, email: str | None, exclude_id: int | None = None) -> None:
    if not email:
        return
    stmt = select(Customer.id).where(func.lower(Customer.email) == email.lower())
    if exclude_id:
        stmt = stmt.where(Customer.id != exclude_id)
    if db.scalar(stmt):
        raise Conflict("email_taken", "Another customer already uses this email.")


@router.get("", response_model=Page[CustomerOut])
def list_customers(
    db: DbSession,
    _: CurrentUser,
    params: PageParams,
    search: str | None = None,
    active_only: bool = False,
):
    stmt = select(Customer).order_by(Customer.name)
    if search:
        p = like(search)
        stmt = stmt.where(or_(Customer.name.ilike(p), Customer.email.ilike(p), Customer.phone.ilike(p)))
    if active_only:
        stmt = stmt.where(Customer.is_active.is_(True))
    items, total = paginate(db, stmt, params)
    return Page(items=items, total=total, page=params.page, page_size=params.page_size)


@router.get("/{customer_id}", response_model=CustomerOut)
def get_customer(customer_id: int, db: DbSession, _: CurrentUser):
    return _get(db, customer_id)


@router.post("", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
def create_customer(data: CustomerCreate, db: DbSession, _: CurrentUser):
    _ensure_unique_email(db, data.email)
    customer = Customer(**data.model_dump())
    db.add(customer)
    db.commit()
    return customer


@router.patch("/{customer_id}", response_model=CustomerOut)
def update_customer(customer_id: int, data: CustomerUpdate, db: DbSession, _: CurrentUser):
    customer = _get(db, customer_id)
    changes = data.model_dump(exclude_unset=True)
    if "email" in changes:
        _ensure_unique_email(db, changes["email"], customer.id)
    for field, value in changes.items():
        if field in ("name", "is_active") and value is None:
            continue
        setattr(customer, field, value)
    db.commit()
    return customer


@router.delete("/{customer_id}", response_model=Message)
def delete_customer(customer_id: int, db: DbSession, _: ManagerOrAdmin):
    """Customers with orders are deactivated (history is kept); others are deleted."""
    customer = _get(db, customer_id)
    if db.scalar(select(exists().where(Order.customer_id == customer.id))):
        customer.is_active = False
        db.commit()
        return Message(message="Customer has orders, so it was deactivated instead of deleted.")
    db.delete(customer)
    db.commit()
    return Message(message="Customer deleted.")

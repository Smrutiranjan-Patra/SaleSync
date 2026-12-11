from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Generic, TypeVar

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    PlainSerializer,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.models import (
    ApprovalStatus,
    EmailStatus,
    MovementType,
    Order,
    OrderStatus,
    Role,
)

T = TypeVar("T")

# Money is a Decimal internally (exact arithmetic) and a number in JSON.
Money = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=150)]
OptionalText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


class Message(BaseModel):
    message: str


# ---------- Auth & users ----------

class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(ORM):
    id: int
    email: EmailStr
    full_name: str
    role: Role
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class UserCreate(BaseModel):
    email: EmailStr
    full_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
    password: str = Field(min_length=8, max_length=128)
    role: Role


class UserUpdate(BaseModel):
    full_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)] | None = None
    role: Role | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)


class AppConfigOut(BaseModel):
    approval_threshold: Money
    currency: str
    mail_ui_url: str


# ---------- Customers ----------

Phone = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[0-9+\-() ]{6,30}$")]


class CustomerCreate(BaseModel):
    name: Name
    email: EmailStr | None = None
    phone: Phone | None = None
    address: OptionalText = None

    @field_validator("email", "phone", "address", mode="before")
    @classmethod
    def blank_to_none(cls, v):
        return None if isinstance(v, str) and not v.strip() else v


class CustomerUpdate(CustomerCreate):
    name: Name | None = None
    is_active: bool | None = None


class CustomerOut(ORM):
    id: int
    name: str
    email: str | None
    phone: str | None
    address: str | None
    is_active: bool
    created_at: datetime


# ---------- Products & stock ----------

Sku = Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z0-9_-]{2,50}$")]
Price = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]


class ProductCreate(BaseModel):
    sku: Sku
    name: Name
    description: OptionalText = None
    price: Price
    stock_qty: int = Field(default=0, ge=0, le=1_000_000)
    reorder_level: int = Field(default=10, ge=0, le=1_000_000)


class ProductUpdate(BaseModel):
    """Stock is not editable here; use a stock adjustment so it is audited."""

    sku: Sku | None = None
    name: Name | None = None
    description: OptionalText = None
    price: Price | None = None
    reorder_level: int | None = Field(default=None, ge=0, le=1_000_000)
    is_active: bool | None = None


class ProductOut(ORM):
    id: int
    sku: str
    name: str
    description: str | None
    price: Money
    stock_qty: int
    reserved_qty: int
    available_qty: int
    reorder_level: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class StockAdjustment(BaseModel):
    quantity_change: int = Field(ge=-1_000_000, le=1_000_000)
    note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=255)]

    @field_validator("quantity_change")
    @classmethod
    def non_zero(cls, v: int) -> int:
        if v == 0:
            raise ValueError("Quantity change cannot be zero")
        return v


class StockMovementOut(BaseModel):
    id: int
    product_id: int
    movement_type: MovementType
    quantity_change: int
    balance_after: int
    reference: str | None
    note: str | None
    created_by_name: str | None
    created_at: datetime


# ---------- Orders & approvals ----------

class OrderItemIn(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=100_000)


class OrderCreate(BaseModel):
    customer_id: int = Field(gt=0)
    items: list[OrderItemIn] = Field(min_length=1, max_length=50)
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None

    @model_validator(mode="after")
    def unique_products(self):
        ids = [i.product_id for i in self.items]
        if len(ids) != len(set(ids)):
            raise ValueError("Each product may appear only once; combine the quantities instead")
        return self


class OrderItemOut(BaseModel):
    id: int
    product_id: int
    product_sku: str
    product_name: str
    quantity: int
    unit_price: Money
    line_total: Money


class ApprovalOut(BaseModel):
    status: ApprovalStatus
    requested_at: datetime
    decided_at: datetime | None
    decided_by_name: str | None
    comment: str | None


class OrderSummary(BaseModel):
    id: int
    order_number: str
    customer_id: int
    customer_name: str
    created_by_id: int
    created_by_name: str
    status: OrderStatus
    total_amount: Money
    item_count: int
    requires_approval: bool
    approval: ApprovalOut | None
    created_at: datetime
    completed_at: datetime | None

    @classmethod
    def from_order(cls, o: Order, **extra):
        a = o.approval
        return cls(
            id=o.id,
            order_number=o.order_number,
            customer_id=o.customer_id,
            customer_name=o.customer.name,
            created_by_id=o.created_by_id,
            created_by_name=o.created_by.full_name,
            status=o.status,
            total_amount=o.total_amount,
            item_count=len(o.items),
            requires_approval=a is not None,
            approval=ApprovalOut(
                status=a.status,
                requested_at=a.requested_at,
                decided_at=a.decided_at,
                decided_by_name=a.decided_by.full_name if a.decided_by else None,
                comment=a.comment,
            )
            if a
            else None,
            created_at=o.created_at,
            completed_at=o.completed_at,
            **extra,
        )


class OrderDetail(OrderSummary):
    notes: str | None
    customer_email: str | None
    updated_at: datetime
    items: list[OrderItemOut]

    @classmethod
    def from_order(cls, o: Order):
        return super().from_order(
            o,
            notes=o.notes,
            customer_email=o.customer.email,
            updated_at=o.updated_at,
            items=[
                OrderItemOut(
                    id=i.id,
                    product_id=i.product_id,
                    product_sku=i.product.sku,
                    product_name=i.product.name,
                    quantity=i.quantity,
                    unit_price=i.unit_price,
                    line_total=i.line_total,
                )
                for i in o.items
            ],
        )


class ApproveRequest(BaseModel):
    comment: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None


class RejectRequest(BaseModel):
    comment: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


# ---------- Email log ----------

class EmailLogOut(ORM):
    id: int
    recipient: str
    subject: str
    body: str
    status: EmailStatus
    error: str | None
    order_id: int | None
    created_at: datetime


# ---------- Dashboard ----------

class DailySales(BaseModel):
    day: date
    orders: int
    amount: Money


class LowStockItem(BaseModel):
    id: int
    sku: str
    name: str
    stock_qty: int
    reserved_qty: int
    available_qty: int
    reorder_level: int


class DashboardOut(BaseModel):
    scope: str  # "all" or "mine"
    total_sales: Money
    completed_orders: int
    orders_by_status: dict[str, int]
    pending_approvals: int
    approvals_approved: int
    approvals_rejected: int
    sales_last_7_days: list[DailySales]
    active_products: int
    total_units_in_stock: int
    reserved_units: int
    inventory_value: Money
    low_stock: list[LowStockItem]
    recent_orders: list[OrderSummary]
    approval_threshold: Money

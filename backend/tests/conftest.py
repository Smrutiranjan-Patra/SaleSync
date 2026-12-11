import os

# Point the app at the dedicated test database before anything imports settings.
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "mysql+pymysql://app:app_password@db:3306/sales_test"
)
os.environ["APPROVAL_THRESHOLD"] = "50000"

from decimal import Decimal  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Customer, Product, Role, User  # noqa: E402
from app.services import email_service  # noqa: E402

PASSWORD = "Password@1"


@pytest.fixture(scope="session", autouse=True)
def schema():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture(autouse=True)
def clean_tables(schema):
    with engine.begin() as conn:
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(text(f"TRUNCATE TABLE `{table.name}`"))
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 1"))


@pytest.fixture(autouse=True)
def outbox(monkeypatch):
    """Capture emails instead of talking to SMTP."""
    sent: list[dict] = []
    monkeypatch.setattr(
        email_service, "_deliver", lambda to, subject, body: sent.append({"to": to, "subject": subject, "body": body})
    )
    return sent


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def data():
    """Users for every role, one customer, a cheap and an expensive product."""
    with SessionLocal() as db:
        users = {
            key: User(email=f"{key}@test.com", full_name=key.title(), hashed_password=hash_password(PASSWORD), role=role)
            for key, role in [
                ("admin", Role.admin),
                ("manager", Role.manager),
                ("manager2", Role.manager),
                ("sales", Role.sales),
                ("sales2", Role.sales),
            ]
        }
        customer = Customer(name="Test Customer", email="customer@test.com")
        cheap = Product(sku="CHEAP-1", name="Cable", price=Decimal("100.00"), stock_qty=50, reorder_level=5)
        pricey = Product(sku="PRICEY-1", name="Laptop", price=Decimal("30000.00"), stock_qty=10, reorder_level=2)
        db.add_all([*users.values(), customer, cheap, pricey])
        db.commit()
        return {
            "users": {k: u.id for k, u in users.items()},
            "customer_id": customer.id,
            "cheap_id": cheap.id,
            "pricey_id": pricey.id,
        }


def auth(client: TestClient, who: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"email": f"{who}@test.com", "password": PASSWORD})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def get_product(product_id: int) -> Product:
    with SessionLocal() as db:
        return db.get(Product, product_id)

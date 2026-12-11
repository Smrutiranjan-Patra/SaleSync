from tests.conftest import auth, get_product


def test_login_success_and_me(client, data):
    headers = auth(client, "sales")
    res = client.get("/api/v1/auth/me", headers=headers)
    assert res.status_code == 200
    assert res.json()["role"] == "sales"


def test_login_wrong_password(client, data):
    res = client.post("/api/v1/auth/login", json={"email": "sales@test.com", "password": "wrong"})
    assert res.status_code == 401
    assert res.json()["code"] == "invalid_credentials"


def test_requires_token(client):
    res = client.get("/api/v1/products")
    assert res.status_code == 401
    assert res.json()["code"] == "not_authenticated"


def test_invalid_token(client):
    res = client.get("/api/v1/products", headers={"Authorization": "Bearer nonsense"})
    assert res.status_code == 401


def test_sales_cannot_create_product(client, data):
    res = client.post(
        "/api/v1/products",
        headers=auth(client, "sales"),
        json={"sku": "NEW-1", "name": "New", "price": 10},
    )
    assert res.status_code == 403


def test_sales_cannot_list_users(client, data):
    assert client.get("/api/v1/users", headers=auth(client, "sales")).status_code == 403


def test_manager_creates_product_with_opening_stock(client, data):
    headers = auth(client, "manager")
    res = client.post(
        "/api/v1/products",
        headers=headers,
        json={"sku": "new-1", "name": "New Item", "price": "12.50", "stock_qty": 7},
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["sku"] == "NEW-1"
    assert body["available_qty"] == 7

    moves = client.get(f"/api/v1/products/{body['id']}/movements", headers=headers).json()
    assert moves["total"] == 1
    assert moves["items"][0]["movement_type"] == "INITIAL"


def test_duplicate_sku_conflict(client, data):
    res = client.post(
        "/api/v1/products",
        headers=auth(client, "manager"),
        json={"sku": "cheap-1", "name": "Dup", "price": 1},
    )
    assert res.status_code == 409
    assert res.json()["code"] == "sku_taken"


def test_product_validation_errors(client, data):
    res = client.post(
        "/api/v1/products",
        headers=auth(client, "manager"),
        json={"sku": "bad sku!", "name": "x", "price": -5},
    )
    assert res.status_code == 422
    fields = {d["field"] for d in res.json()["details"]}
    assert {"sku", "name", "price"} <= fields


def test_stock_adjustment(client, data):
    headers = auth(client, "manager")
    res = client.post(
        f"/api/v1/products/{data['cheap_id']}/stock-adjustments",
        headers=headers,
        json={"quantity_change": -10, "note": "Damaged in storage"},
    )
    assert res.status_code == 200
    assert res.json()["stock_qty"] == 40

    res = client.post(
        f"/api/v1/products/{data['cheap_id']}/stock-adjustments",
        headers=headers,
        json={"quantity_change": -100, "note": "Too many"},
    )
    assert res.status_code == 409
    assert get_product(data["cheap_id"]).stock_qty == 40


def test_cannot_adjust_below_reserved(client, data):
    # Reserve 2 laptops (60,000 > threshold) then try to remove 9 of 10.
    client.post(
        "/api/v1/orders",
        headers=auth(client, "sales"),
        json={"customer_id": data["customer_id"], "items": [{"product_id": data["pricey_id"], "quantity": 2}]},
    )
    res = client.post(
        f"/api/v1/products/{data['pricey_id']}/stock-adjustments",
        headers=auth(client, "manager"),
        json={"quantity_change": -9, "note": "Audit"},
    )
    assert res.status_code == 409
    assert res.json()["code"] == "stock_reserved"


def test_delete_product_used_in_orders_deactivates(client, data):
    client.post(
        "/api/v1/orders",
        headers=auth(client, "sales"),
        json={"customer_id": data["customer_id"], "items": [{"product_id": data["cheap_id"], "quantity": 1}]},
    )
    res = client.delete(f"/api/v1/products/{data['cheap_id']}", headers=auth(client, "manager"))
    assert res.status_code == 200
    assert get_product(data["cheap_id"]).is_active is False


def test_expired_deployment_blocks_api(client, data, monkeypatch):
    from datetime import datetime

    from app.core.config import settings

    assert client.get("/api/v1/status").json() == {"expired": False, "expires_at": None}

    monkeypatch.setattr(settings, "app_expires_at", datetime(2000, 1, 1))
    res = client.post("/api/v1/auth/login", json={"email": "sales@test.com", "password": "Password@1"})
    assert res.status_code == 410
    assert res.json()["code"] == "app_expired"
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/v1/status").json()["expired"] is True

    monkeypatch.setattr(settings, "app_expires_at", datetime(2999, 1, 1))
    assert client.post("/api/v1/auth/login", json={"email": "sales@test.com", "password": "Password@1"}).status_code == 200

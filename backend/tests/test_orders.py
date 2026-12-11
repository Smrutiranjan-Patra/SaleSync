import threading

from fastapi.testclient import TestClient

from app.core.database import SessionLocal
from app.main import app
from app.models import EmailLog
from tests.conftest import auth, get_product


def order_body(data, product_key="cheap_id", qty=1):
    return {"customer_id": data["customer_id"], "items": [{"product_id": data[product_key], "quantity": qty}]}


def create(client, data, who="sales", product_key="cheap_id", qty=1):
    return client.post("/api/v1/orders", headers=auth(client, who), json=order_body(data, product_key, qty))


# ---------- Creation ----------

def test_small_order_completes_and_deducts_stock(client, data, outbox):
    res = create(client, data, qty=5)
    assert res.status_code == 201, res.text
    order = res.json()
    assert order["status"] == "COMPLETED"
    assert order["requires_approval"] is False
    assert order["total_amount"] == 500.0
    assert order["items"][0]["unit_price"] == 100.0

    product = get_product(data["cheap_id"])
    assert (product.stock_qty, product.reserved_qty) == (45, 0)
    assert outbox == []


def test_large_order_needs_approval_reserves_stock_and_emails_managers(client, data, outbox):
    res = create(client, data, product_key="pricey_id", qty=2)  # 60,000 > 50,000
    assert res.status_code == 201
    order = res.json()
    assert order["status"] == "PENDING_APPROVAL"
    assert order["approval"]["status"] == "PENDING"

    product = get_product(data["pricey_id"])
    assert (product.stock_qty, product.reserved_qty) == (10, 2)

    assert sorted(m["to"] for m in outbox) == ["manager2@test.com", "manager@test.com"]
    assert order["order_number"] in outbox[0]["subject"]
    with SessionLocal() as db:
        assert db.query(EmailLog).filter_by(order_id=order["id"]).count() == 2


def test_total_equal_to_threshold_does_not_need_approval(client, data):
    res = create(client, data, qty=500)  # 500 x 100 = 50,000, but only 50 in stock
    assert res.status_code == 409
    client.post(
        f"/api/v1/products/{data['cheap_id']}/stock-adjustments",
        headers=auth(client, "manager"),
        json={"quantity_change": 450, "note": "Restock"},
    )
    res = create(client, data, qty=500)
    assert res.json()["status"] == "COMPLETED"


def test_insufficient_stock(client, data):
    res = create(client, data, product_key="pricey_id", qty=11)
    assert res.status_code == 409
    body = res.json()
    assert body["code"] == "insufficient_stock"
    assert body["details"][0]["available"] == 10


def test_reserved_stock_is_not_available_to_other_orders(client, data):
    create(client, data, product_key="pricey_id", qty=8)  # reserves 8 of 10
    res = create(client, data, who="sales2", product_key="pricey_id", qty=3)
    assert res.status_code == 409
    assert res.json()["details"][0]["available"] == 2


def test_order_validation(client, data):
    headers = auth(client, "sales")
    res = client.post("/api/v1/orders", headers=headers, json={"customer_id": data["customer_id"], "items": []})
    assert res.status_code == 422

    dup = {
        "customer_id": data["customer_id"],
        "items": [{"product_id": data["cheap_id"], "quantity": 1}, {"product_id": data["cheap_id"], "quantity": 2}],
    }
    assert client.post("/api/v1/orders", headers=headers, json=dup).status_code == 422

    zero = order_body(data, qty=0)
    assert client.post("/api/v1/orders", headers=headers, json=zero).status_code == 422

    bad_customer = {**order_body(data), "customer_id": 99999}
    res = client.post("/api/v1/orders", headers=headers, json=bad_customer)
    assert res.status_code == 400
    assert res.json()["code"] == "invalid_customer"


def test_client_cannot_set_price(client, data):
    body = order_body(data, qty=1)
    body["items"][0]["unit_price"] = 0.01
    res = client.post("/api/v1/orders", headers=auth(client, "sales"), json=body)
    assert res.json()["total_amount"] == 100.0


# ---------- Approval workflow ----------

def test_approve_completes_order_and_notifies_creator(client, data, outbox):
    order = create(client, data, product_key="pricey_id", qty=2).json()
    outbox.clear()

    res = client.post(
        f"/api/v1/approvals/{order['id']}/approve", headers=auth(client, "manager"), json={"comment": "OK"}
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "COMPLETED"
    assert body["approval"]["status"] == "APPROVED"
    assert body["approval"]["decided_by_name"] == "Manager"

    product = get_product(data["pricey_id"])
    assert (product.stock_qty, product.reserved_qty) == (8, 0)
    assert [m["to"] for m in outbox] == ["sales@test.com"]
    assert "approved" in outbox[0]["subject"]


def test_reject_releases_reservation_and_notifies_creator(client, data, outbox):
    order = create(client, data, product_key="pricey_id", qty=2).json()
    outbox.clear()

    headers = auth(client, "manager")
    res = client.post(f"/api/v1/approvals/{order['id']}/reject", headers=headers, json={})
    assert res.status_code == 422  # reason is required

    res = client.post(
        f"/api/v1/approvals/{order['id']}/reject", headers=headers, json={"comment": "Budget exceeded"}
    )
    assert res.status_code == 200
    assert res.json()["status"] == "REJECTED"

    product = get_product(data["pricey_id"])
    assert (product.stock_qty, product.reserved_qty) == (10, 0)
    assert [m["to"] for m in outbox] == ["sales@test.com"]
    assert "Budget exceeded" in outbox[0]["body"]


def test_cannot_decide_twice(client, data):
    order = create(client, data, product_key="pricey_id", qty=2).json()
    headers = auth(client, "manager")
    assert client.post(f"/api/v1/approvals/{order['id']}/approve", headers=headers, json={}).status_code == 200
    res = client.post(f"/api/v1/approvals/{order['id']}/reject", headers=headers, json={"comment": "Late"})
    assert res.status_code == 409
    assert res.json()["code"] == "invalid_order_state"


def test_sales_cannot_approve(client, data):
    order = create(client, data, product_key="pricey_id", qty=2).json()
    res = client.post(f"/api/v1/approvals/{order['id']}/approve", headers=auth(client, "sales2"), json={})
    assert res.status_code == 403


def test_manager_cannot_approve_own_order(client, data):
    order = create(client, data, who="manager", product_key="pricey_id", qty=2).json()
    res = client.post(f"/api/v1/approvals/{order['id']}/approve", headers=auth(client, "manager"), json={})
    assert res.status_code == 403
    assert res.json()["code"] == "self_approval"
    res = client.post(f"/api/v1/approvals/{order['id']}/approve", headers=auth(client, "manager2"), json={})
    assert res.status_code == 200


def test_cancel_pending_order(client, data):
    order = create(client, data, product_key="pricey_id", qty=2).json()

    res = client.post(f"/api/v1/orders/{order['id']}/cancel", headers=auth(client, "sales2"))
    assert res.status_code == 404  # other sales users cannot even see it

    res = client.post(f"/api/v1/orders/{order['id']}/cancel", headers=auth(client, "sales"))
    assert res.status_code == 200
    assert res.json()["status"] == "CANCELLED"
    assert get_product(data["pricey_id"]).reserved_qty == 0

    res = client.post(f"/api/v1/approvals/{order['id']}/approve", headers=auth(client, "manager"), json={})
    assert res.status_code == 409


def test_sales_sees_only_own_orders(client, data):
    create(client, data, who="sales")
    create(client, data, who="sales2")
    assert client.get("/api/v1/orders", headers=auth(client, "sales")).json()["total"] == 1
    assert client.get("/api/v1/orders", headers=auth(client, "manager")).json()["total"] == 2


def test_approvals_queue(client, data):
    create(client, data, product_key="pricey_id", qty=2)
    create(client, data)
    res = client.get("/api/v1/approvals", headers=auth(client, "manager"))
    assert res.status_code == 200
    assert res.json()["total"] == 1


def test_email_failure_does_not_break_order(client, data, monkeypatch):
    from app.services import email_service

    def boom(*_):
        raise ConnectionRefusedError("SMTP down")

    monkeypatch.setattr(email_service, "_deliver", boom)
    res = create(client, data, product_key="pricey_id", qty=2)
    assert res.status_code == 201
    with SessionLocal() as db:
        logs = db.query(EmailLog).all()
        assert logs and all(log.status.value == "FAILED" for log in logs)


def test_dashboard(client, data):
    create(client, data, qty=3)
    create(client, data, product_key="pricey_id", qty=2)
    res = client.get("/api/v1/dashboard", headers=auth(client, "manager"))
    assert res.status_code == 200
    body = res.json()
    assert body["total_sales"] == 300.0
    assert body["pending_approvals"] == 1
    assert body["orders_by_status"]["COMPLETED"] == 1
    assert len(body["sales_last_7_days"]) == 7
    assert body["sales_last_7_days"][-1]["amount"] == 300.0


# ---------- Concurrency ----------

def test_concurrent_orders_cannot_oversell(client, data):
    """Two users race for the last 10 laptops; row locks let exactly one win."""
    headers = {who: auth(client, who) for who in ("sales", "sales2")}
    body = order_body(data, "pricey_id", 10)
    barrier = threading.Barrier(2)
    results: list[int] = []

    def place(who):
        with TestClient(app) as c:
            barrier.wait()
            results.append(c.post("/api/v1/orders", headers=headers[who], json=body).status_code)

    threads = [threading.Thread(target=place, args=(w,)) for w in headers]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sorted(results) == [201, 409]
    product = get_product(data["pricey_id"])
    assert product.reserved_qty == 10
    assert product.stock_qty == 10


def test_concurrent_approve_and_reject(client, data):
    order = create(client, data, product_key="pricey_id", qty=2).json()
    headers = {"manager": auth(client, "manager"), "manager2": auth(client, "manager2")}
    barrier = threading.Barrier(2)
    results: list[int] = []

    def decide(who, action, payload):
        with TestClient(app) as c:
            barrier.wait()
            results.append(c.post(f"/api/v1/approvals/{order['id']}/{action}", headers=headers[who], json=payload).status_code)

    threads = [
        threading.Thread(target=decide, args=("manager", "approve", {})),
        threading.Thread(target=decide, args=("manager2", "reject", {"comment": "No"})),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sorted(results) == [200, 409]
    product = get_product(data["pricey_id"])
    assert product.reserved_qty == 0
    assert product.stock_qty in (8, 10)

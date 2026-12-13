import threading
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select

from app.errors import AppError
from app.models import CartItem, Mandate, MandateMode, Order
from app.services import orders as order_service


def future(days=3):
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()


def make_slip(client, **changes):
    data = {
        "name": "Run gear",
        "budget": "3000",
        "allowed_categories": ["Footwear", "Sports"],
        "max_item_price": "2500",
        "expires_at": future(),
        "mode": "AUTO_WITHIN_LIMITS",
    }
    data.update(changes)
    res = client.post("/api/mandates", json=data)
    assert res.status_code == 201
    return res.json()["id"]


def add(client, product_id, quantity):
    return client.post("/api/cart/items", json={"product_id": product_id, "quantity": quantity})


def pay(client, mandate_id):
    return client.post(f"/api/orders/checkout?mandate_id={mandate_id}")


def slip_info(client, mandate_id):
    return client.get(f"/api/mandates/{mandate_id}").json()


def test_approved_purchase_updates_spent(auth_client, products):
    slip = make_slip(auth_client)
    add(auth_client, products[0].id, 1)  # shoes, 2399
    assert pay(auth_client, slip).status_code == 201
    info = slip_info(auth_client, slip)
    assert Decimal(info["spent"]) == Decimal("2399")
    assert Decimal(info["remaining"]) == Decimal("601")


def test_ask_first_stops_with_409(auth_client, db, products):
    slip = make_slip(auth_client, mode="ASK_FIRST")
    add(auth_client, products[0].id, 1)
    assert pay(auth_client, slip).status_code == 409
    assert len(auth_client.get("/api/cart").json()["items"]) == 1
    assert db.scalar(select(func.count()).select_from(Order)) == 0


def test_banned_category_is_403_and_nothing_changes(auth_client, products):
    slip = make_slip(auth_client)
    add(auth_client, products[2].id, 1)  # smartwatch, Electronics
    assert pay(auth_client, slip).status_code == 403
    assert auth_client.get(f"/api/products/{products[2].id}").json()["stock"] == 2
    assert Decimal(slip_info(auth_client, slip)["spent"]) == 0


def test_budget_runs_out_over_two_buys(auth_client, products):
    slip = make_slip(auth_client)
    add(auth_client, products[0].id, 1)  # 2399, leaves 601
    assert pay(auth_client, slip).status_code == 201
    add(auth_client, products[1].id, 3)  # 3 socks = 897
    assert pay(auth_client, slip).status_code == 403


def test_check_is_a_dry_run(auth_client, products):
    slip = make_slip(auth_client)
    add(auth_client, products[0].id, 1)
    res = auth_client.post(f"/api/mandates/{slip}/check")
    assert res.status_code == 200
    assert res.json()["outcome"] == "APPROVE"
    assert Decimal(slip_info(auth_client, slip)["spent"]) == 0
    assert len(auth_client.get("/api/cart").json()["items"]) == 1


def test_two_checkouts_cannot_both_spend_the_slip(db, user, products, session_factory):
    slip = Mandate(
        user_id=user.id, name="Race slip", budget=Decimal("3000.00"),
        allowed_categories=["Footwear"],
        expires_at=datetime.now(timezone.utc) + timedelta(days=1),
        mode=MandateMode.AUTO_WITHIN_LIMITS,
    )
    db.add(slip)
    db.add(CartItem(user_id=user.id, product_id=products[0].id, quantity=1))
    db.commit()
    user_id, slip_id = user.id, slip.id
    db.close()

    start_together = threading.Barrier(2)
    results = []

    def buy():
        session = session_factory()
        try:
            start_together.wait()
            order_service.checkout(session, user_id, slip_id)
            results.append("ok")
        except AppError:
            results.append("stopped")
        finally:
            session.close()

    threads = [threading.Thread(target=buy) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert results.count("ok") == 1
    with session_factory() as check:
        assert check.get(Mandate, slip_id).spent == Decimal("2399.00")
        assert check.scalar(select(func.count()).select_from(Order)) == 1

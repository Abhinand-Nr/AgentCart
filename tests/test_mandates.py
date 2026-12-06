from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app.models import Mandate, User
from app.security import create_access_token


def future(days=3):
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()


def body(**changes):
    data = {
        "name": "Weekend run gear",
        "budget": "3000",
        "allowed_categories": ["Footwear", "Sports"],
        "max_item_price": "2500",
        "expires_at": future(),
        "mode": "ASK_FIRST",
    }
    data.update(changes)
    return data


def test_create_mandate(auth_client, products):
    res = auth_client.post("/api/mandates", json=body())
    assert res.status_code == 201
    m = res.json()
    assert m["effective_status"] == "ACTIVE"
    assert Decimal(m["spent"]) == 0
    assert Decimal(m["remaining"]) == Decimal("3000")


def test_unknown_category_is_400(auth_client, products):
    res = auth_client.post("/api/mandates", json=body(allowed_categories=["footwear"]))
    assert res.status_code == 400


def test_past_expiry_is_400(auth_client, products):
    past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    assert auth_client.post("/api/mandates", json=body(expires_at=past)).status_code == 400


def test_expiry_without_timezone_is_422(auth_client, products):
    assert auth_client.post("/api/mandates", json=body(expires_at="2030-01-01T10:00:00")).status_code == 422


def test_item_cap_above_budget_is_400(auth_client, products):
    assert auth_client.post("/api/mandates", json=body(max_item_price="5000")).status_code == 400


def test_revoke_twice_is_safe(auth_client, products):
    mandate_id = auth_client.post("/api/mandates", json=body()).json()["id"]
    first = auth_client.post(f"/api/mandates/{mandate_id}/revoke").json()
    second = auth_client.post(f"/api/mandates/{mandate_id}/revoke").json()
    assert first["status"] == "REVOKED"
    assert first["revoked_at"] == second["revoked_at"]


def test_expired_mandate_shows_expired(auth_client, db, user, products):
    db.add(Mandate(
        user_id=user.id, name="Old slip", budget=Decimal("100"),
        allowed_categories=["Sports"],
        expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
    ))
    db.commit()
    mandates = auth_client.get("/api/mandates").json()
    assert mandates[0]["effective_status"] == "EXPIRED"


def test_cannot_see_someone_elses_mandate(auth_client, db, products):
    mandate_id = auth_client.post("/api/mandates", json=body()).json()["id"]
    friend = User(email="friend@example.com", password_hash="x")
    db.add(friend)
    db.commit()
    auth_client.headers["Authorization"] = f"Bearer {create_access_token(friend.id)}"
    assert auth_client.get(f"/api/mandates/{mandate_id}").status_code == 404
    assert auth_client.get("/api/mandates").json() == []
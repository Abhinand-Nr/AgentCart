from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app.models import Mandate, MandateMode, User
from app.security import create_access_token, hash_agent_key


def future(days=3):
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()


def make_slip(client):
    res = client.post("/api/mandates", json={
        "name": "Run gear",
        "budget": "3000",
        "allowed_categories": ["Footwear", "Sports"],
        "expires_at": future(),
        "mode": "AUTO_WITHIN_LIMITS",
    })
    assert res.status_code == 201
    return res.json()["id"]


def make_key(client, mandate_id):
    res = client.post(f"/api/mandates/{mandate_id}/key")
    assert res.status_code == 201
    return res.json()["key"]


def whoami(client, key):
    return client.get("/api/agent/whoami", headers={"X-Agent-Key": key})


def actions(client):
    return [entry["action"] for entry in client.get("/api/audit").json()]


def test_key_is_shown_once_and_stored_hashed(auth_client, db, products):
    slip = make_slip(auth_client)
    key = make_key(auth_client, slip)
    assert key.startswith("ac_")

    stored = db.get(Mandate, slip)
    db.refresh(stored)
    assert stored.key_hash == hash_agent_key(key)
    assert stored.key_hash != key

    # Reading the mandate later never shows the key again
    assert key not in auth_client.get(f"/api/mandates/{slip}").text


def test_key_opens_the_agent_door(auth_client, products):
    slip = make_slip(auth_client)
    key = make_key(auth_client, slip)
    res = whoami(auth_client, key)
    assert res.status_code == 200
    assert res.json()["id"] == slip


def test_wrong_or_missing_key_is_401(client):
    assert client.get("/api/agent/whoami", headers={"X-Agent-Key": "ac_madeup"}).status_code == 401
    assert client.get("/api/agent/whoami").status_code == 401


def test_revoked_key_fails(auth_client, products):
    slip = make_slip(auth_client)
    key = make_key(auth_client, slip)
    auth_client.post(f"/api/mandates/{slip}/revoke")
    assert whoami(auth_client, key).status_code == 401


def test_new_key_replaces_old(auth_client, products):
    slip = make_slip(auth_client)
    old = make_key(auth_client, slip)
    new = make_key(auth_client, slip)
    assert whoami(auth_client, old).status_code == 401
    assert whoami(auth_client, new).status_code == 200


def test_expired_mandate_key_fails(client, db, user):
    key = "ac_expired-test-key"
    db.add(Mandate(
        user_id=user.id, name="Old slip", budget=Decimal("100"),
        allowed_categories=["Sports"], mode=MandateMode.AUTO_WITHIN_LIMITS,
        expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
        key_hash=hash_agent_key(key), key_prefix=key[:10],
    ))
    db.commit()
    assert whoami(client, key).status_code == 401


def test_no_key_for_revoked_mandate(auth_client, products):
    slip = make_slip(auth_client)
    auth_client.post(f"/api/mandates/{slip}/revoke")
    assert auth_client.post(f"/api/mandates/{slip}/key").status_code == 400


def test_audit_log_tells_the_story(auth_client, products):
    slip = make_slip(auth_client)
    key = make_key(auth_client, slip)
    auth_client.post(f"/api/mandates/{slip}/revoke")
    whoami(auth_client, key)  # the agent tries a dead key

    assert actions(auth_client) == ["key.rejected", "mandate.revoked", "key.issued", "mandate.created"]


def test_audit_log_never_contains_the_key(auth_client, products):
    slip = make_slip(auth_client)
    key = make_key(auth_client, slip)
    assert key not in auth_client.get("/api/audit").text


def test_audit_log_records_a_paid_checkout(auth_client, products):
    slip = make_slip(auth_client)
    auth_client.post("/api/cart/items", json={"product_id": products[0].id, "quantity": 1})
    assert auth_client.post(f"/api/orders/checkout?mandate_id={slip}").status_code == 201
    assert actions(auth_client)[0] == "checkout.approved"


def test_you_only_see_your_own_audit_log(auth_client, db, products):
    make_slip(auth_client)
    friend = User(email="friend@example.com", password_hash="x")
    db.add(friend)
    db.commit()
    auth_client.headers["Authorization"] = f"Bearer {create_access_token(friend.id)}"
    assert auth_client.get("/api/audit").json() == []

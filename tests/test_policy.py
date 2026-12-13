from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.models import Mandate, MandateMode, MandateStatus
from app.policy import Line, Outcome, evaluate

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc)

SHOES = Line("Running Shoes", "Footwear", Decimal("2399.00"), 1)
SOCKS = Line("Cotton Socks", "Sports", Decimal("299.00"), 1)
CABLE = Line("USB Cable", "Electronics", Decimal("199.00"), 1)
WATCH = Line("Smartwatch", "Electronics", Decimal("4999.00"), 1)


def socks(quantity):
    return Line("Cotton Socks", "Sports", Decimal("299.00"), quantity)


def slip(**changes):
    """A normal, healthy slip. Each test changes only what it is testing."""
    data = dict(
        name="Test slip",
        budget=Decimal("3000.00"),
        spent=Decimal("0.00"),
        allowed_categories=["Footwear", "Sports"],
        max_item_price=Decimal("2500.00"),
        expires_at=NOW + timedelta(days=2),
        mode=MandateMode.AUTO_WITHIN_LIMITS,
        status=MandateStatus.ACTIVE,
    )
    data.update(changes)
    return Mandate(**data)


@pytest.mark.parametrize("lines, changes, expected", [
    pytest.param([SHOES], {}, Outcome.APPROVE, id="one item within limits"),
    pytest.param([SHOES, SOCKS], {}, Outcome.APPROVE, id="two items within limits"),
    pytest.param([SHOES, SOCKS], {"budget": Decimal("2698.00")}, Outcome.APPROVE, id="exactly at budget"),
    pytest.param([SHOES, SOCKS], {"budget": Decimal("2697.99")}, Outcome.REJECT, id="one paisa over budget"),
    pytest.param([SHOES], {"spent": Decimal("1000.00")}, Outcome.REJECT, id="earlier spending leaves too little"),
    pytest.param([socks(11)], {}, Outcome.REJECT, id="quantity pushes it over budget"),
    pytest.param([CABLE], {}, Outcome.REJECT, id="banned category"),
    pytest.param([SHOES], {"max_item_price": Decimal("2000.00")}, Outcome.REJECT, id="item over per-item cap"),
    pytest.param([SHOES], {"max_item_price": None}, Outcome.APPROVE, id="no per-item cap set"),
    pytest.param([SHOES], {"expires_at": NOW - timedelta(minutes=1)}, Outcome.REJECT, id="expired"),
    pytest.param([SHOES], {"expires_at": NOW}, Outcome.REJECT, id="expires exactly now"),
    pytest.param([SHOES], {"status": MandateStatus.REVOKED}, Outcome.REJECT, id="revoked"),
    pytest.param([SHOES], {"mode": MandateMode.ASK_FIRST}, Outcome.NEEDS_APPROVAL, id="ask first, all fine"),
    pytest.param([WATCH], {"mode": MandateMode.ASK_FIRST}, Outcome.REJECT, id="ask first but breaks rules"),
    pytest.param([], {}, Outcome.REJECT, id="empty cart"),
])
def test_evaluate(lines, changes, expected):
    assert evaluate(lines, slip(**changes), NOW).outcome == expected


def test_every_problem_is_listed():
    decision = evaluate([WATCH], slip(status=MandateStatus.REVOKED), NOW)
    # revoked + wrong category + over item cap + over budget
    assert len(decision.reasons) == 4


def test_evaluate_changes_nothing():
    mandate = slip()
    evaluate([SHOES], mandate, NOW)
    assert mandate.spent == Decimal("0.00")
    
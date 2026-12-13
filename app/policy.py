"""The policy engine: reads a mandate (the slip) and a cart, says yes / ask / no.

Pure Python. No database, no FastAPI, no clock. Same inputs in, same answer out.
"""
import enum
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from app.models import Mandate, MandateMode, MandateStatus


class Outcome(str, enum.Enum):
    APPROVE = "APPROVE"
    NEEDS_APPROVAL = "NEEDS_APPROVAL"
    REJECT = "REJECT"


@dataclass(frozen=True)
class Line:
    """One row of the cart, with just what the guard needs to see."""
    name: str
    category: str
    price: Decimal
    quantity: int


@dataclass
class Decision:
    outcome: Outcome
    reasons: list[str]
    total: Decimal


def money(amount: Decimal) -> str:
    return f"₹{amount:,.2f}"


def cart_total(lines: list[Line]) -> Decimal:
    return sum((line.price * line.quantity for line in lines), Decimal("0.00"))


# ---------- Hard rules: break any one and the answer is REJECT ----------

def not_revoked(lines: list[Line], mandate: Mandate, now: datetime) -> list[str]:
    if mandate.status == MandateStatus.REVOKED:
        return ["This mandate was revoked"]
    return []


def not_expired(lines: list[Line], mandate: Mandate, now: datetime) -> list[str]:
    if mandate.expires_at <= now:
        return ["This mandate has expired"]
    return []


def has_items(lines: list[Line], mandate: Mandate, now: datetime) -> list[str]:
    if not lines:
        return ["The cart is empty"]
    return []


def allowed_category(lines: list[Line], mandate: Mandate, now: datetime) -> list[str]:
    return [
        f"{line.name} is in {line.category}, which this mandate doesn't allow"
        for line in lines
        if line.category not in mandate.allowed_categories
    ]


def under_item_cap(lines: list[Line], mandate: Mandate, now: datetime) -> list[str]:
    if mandate.max_item_price is None:
        return []
    return [
        f"{line.name} costs {money(line.price)}, over the {money(mandate.max_item_price)} per-item limit"
        for line in lines
        if line.price > mandate.max_item_price
    ]


def within_budget(lines: list[Line], mandate: Mandate, now: datetime) -> list[str]:
    total = cart_total(lines)
    if total > mandate.remaining:
        return [f"Total {money(total)} is more than the {money(mandate.remaining)} left"]
    return []


# ---------- Ask rules: break any one and the answer is NEEDS_APPROVAL ----------

def ask_first_mode(lines: list[Line], mandate: Mandate, now: datetime) -> list[str]:
    if mandate.mode == MandateMode.ASK_FIRST:
        return ["This mandate asks you before every purchase"]
    return []


HARD_RULES = [not_revoked, not_expired, has_items, allowed_category, under_item_cap, within_budget]
ASK_RULES = [ask_first_mode]


def evaluate(lines: list[Line], mandate: Mandate, now: datetime) -> Decision:
    total = cart_total(lines)

    problems = [reason for rule in HARD_RULES for reason in rule(lines, mandate, now)]
    if problems:
        return Decision(Outcome.REJECT, problems, total)

    questions = [reason for rule in ASK_RULES for reason in rule(lines, mandate, now)]
    if questions:
        return Decision(Outcome.NEEDS_APPROVAL, questions, total)

    return Decision(Outcome.APPROVE, ["Everything is within the mandate"], total)
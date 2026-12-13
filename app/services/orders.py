from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import policy
from app.errors import BadRequestError, ConflictError, NotFoundError, PolicyRejectedError
from app.models import CartItem, Mandate, Order, OrderItem, Product
from app.services import audit

def checkout(db: Session, user_id: int, mandate_id: int | None = None) -> Order:
    try:
        cart_items = db.scalars(
            select(CartItem).where(CartItem.user_id == user_id)
        ).all()
        if not cart_items:
            raise BadRequestError("Your cart is empty")

        # NEW: paying with a slip? Lock the slip first, so two checkouts
        # on the same slip take turns instead of both spending it.
        mandate = None
        if mandate_id is not None:
            mandate = db.scalars(
                select(Mandate)
                .where(Mandate.id == mandate_id, Mandate.user_id == user_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            ).first()
            if mandate is None:

                
                raise NotFoundError(f"Mandate {mandate_id} not found")

        # Lock the product rows (same as Part 9).
        product_ids = [item.product_id for item in cart_items]
        locked = db.scalars(
            select(Product)
            .where(Product.id.in_(product_ids))
            .order_by(Product.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).all()
        products = {p.id: p for p in locked}

        # NEW: ask the guard before touching anything.
        if mandate is not None:
            lines = [
                policy.Line(
                    name=products[item.product_id].name,
                    category=products[item.product_id].category,
                    price=products[item.product_id].price,
                    quantity=item.quantity,
                )
                for item in cart_items
            ]
            decision = policy.evaluate(lines, mandate, datetime.now(timezone.utc))
            if decision.outcome == policy.Outcome.REJECT:
                raise PolicyRejectedError("Mandate said no: " + "; ".join(decision.reasons))
            if decision.outcome == policy.Outcome.NEEDS_APPROVAL:
                raise ConflictError("Needs your approval first: " + "; ".join(decision.reasons))

        order = Order(user_id=user_id, total=Decimal("0.00"))
        total = Decimal("0.00")
        for item in cart_items:
            product = products[item.product_id]
            if product.stock < item.quantity:
                raise ConflictError(f"Only {product.stock} of {product.name} left")

            product.stock -= item.quantity
            order.items.append(OrderItem(
                product_id=product.id,
                product_name=product.name,
                unit_price=product.price,
                quantity=item.quantity,
            ))
            total += product.price * item.quantity

        order.total = total
        if mandate is not None:
            mandate.spent += total  # NEW: the slip remembers what it paid for
        db.add(order)
        for item in cart_items:
            db.delete(item)

        if mandate is not None:  # NEW: write it in the diary, in the same transaction
            db.flush()
            audit.record(db, user_id, "checkout.approved",
                         f"order #{order.id}, total {total}", mandate.id)

        db.commit()
    except Exception:
        db.rollback()
        raise

    db.refresh(order)
    return order


def list_orders(db: Session, user_id: int) -> list[Order]:
    query = (
        select(Order)
        .where(Order.user_id == user_id)
        .options(selectinload(Order.items))
        .order_by(Order.id.desc())
    )
    return list(db.scalars(query).all())


def get_order(db: Session, user_id: int, order_id: int) -> Order:
    order = db.get(Order, order_id)
    if order is None or order.user_id != user_id:
        raise NotFoundError(f"Order {order_id} not found")
    return order
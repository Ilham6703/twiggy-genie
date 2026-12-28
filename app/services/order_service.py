
import math
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

HIGH_VALUE_ORDER_THRESHOLD = Decimal("2000")

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import (
    Cart,
    CartItem,
    Order,
    OrderItem,
    OrderConfirmation,
    Restaurant,
)
from app.services.safety_service import is_dish_safe
from app.db.models import Restaurant


# Approximate city-centre coordinates for evaluation users
CITY_COORDINATES = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Pune": (18.5204, 73.8567),
}

CONFIRMATION_MINUTES = 5
AVERAGE_DELIVERY_SPEED_KMPH = 25


def get_delivery_coordinates(user):
    if user.delivery_lat is not None and user.delivery_lng is not None:
        return user.delivery_lat, user.delivery_lng

    coordinates = CITY_COORDINATES.get(user.city)

    if coordinates is None:
        raise HTTPException(
            status_code=400,
            detail="Delivery coordinates are required for this city",
        )

    return coordinates


def calculate_distance_km(lat1, lng1, lat2, lng2):
    radius = 6371

    lat1, lng1, lat2, lng2 = map(
        math.radians,
        [lat1, lng1, lat2, lng2],
    )

    delta_lat = lat2 - lat1
    delta_lng = lng2 - lng1

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(delta_lng / 2) ** 2
    )

    return 2 * radius * math.asin(math.sqrt(a))


def calculate_eta(cart, user, restaurant):
    delivery_lat, delivery_lng = get_delivery_coordinates(user)

    distance = calculate_distance_km(
        restaurant.lat,
        restaurant.lng,
        delivery_lat,
        delivery_lng,
    )

    travel_minutes = math.ceil(
        distance / AVERAGE_DELIVERY_SPEED_KMPH * 60
    )

    preparation_minutes = max(
        item.dish.prep_minutes for item in cart.items
    )

    return preparation_minutes + travel_minutes


def load_active_cart(db, user, lock=False):
    query = (
        select(Cart)
        .where(
            Cart.user_id == user.id,
            Cart.status == "active",
        )
        .options(
            selectinload(Cart.items).selectinload(CartItem.dish)
        )
    )

    if lock:
        query = query.with_for_update()

    cart = db.scalar(query)

    if cart is None or not cart.items:
        raise HTTPException(
            status_code=400,
            detail="Your cart is empty",
        )

    return cart


def validate_cart(db, cart, user):
    restaurant = db.get(Restaurant, cart.restaurant_id)

    if restaurant is None or not restaurant.is_open:
        raise HTTPException(
            status_code=400,
            detail="Restaurant is unavailable or closed",
        )

    total = Decimal("0")

    for item in cart.items:
        dish = item.dish

        if dish.restaurant_id != restaurant.id:
            raise HTTPException(
                status_code=400,
                detail="Cart contains an invalid restaurant item",
            )

        if not is_dish_safe(dish, user):
            raise HTTPException(
                status_code=400,
                detail=f"{dish.name} violates your dietary or allergen restrictions",
            )

        total += dish.price * item.quantity

    if total > user.budget:
        raise HTTPException(
            status_code=400,
            detail="Order exceeds your budget",
        )

    return restaurant, total


def create_cart_snapshot(cart, total):
    items = sorted(
        [
            {
                "dish_id": item.dish_id,
                "name": item.dish.name,
                "quantity": item.quantity,
                "unit_price": str(item.dish.price),
                "subtotal": str(item.dish.price * item.quantity),
            }
            for item in cart.items
        ],
        key=lambda item: item["dish_id"],
    )

    return {
        "restaurant_id": cart.restaurant_id,
        "items": items,
        "total": str(total),
    }


def preview_order(db: Session, user):
    cart = load_active_cart(db, user)

    restaurant, total = validate_cart(db, cart, user)

    eta_minutes = calculate_eta(cart, user, restaurant)

    snapshot = create_cart_snapshot(cart, total)

    confirmation = OrderConfirmation(
        user_id=user.id,
        cart_id=cart.id,
        cart_snapshot=snapshot,
        expires_at=datetime.now(timezone.utc)
        + timedelta(minutes=CONFIRMATION_MINUTES),
    )

    db.add(confirmation)
    db.flush()

    return {
        "confirmation_id": str(confirmation.id),
        "restaurant": restaurant.name,
        "items": snapshot["items"],
        "total": total,
        "eta_minutes": eta_minutes,
        "expires_in_minutes": CONFIRMATION_MINUTES,
        "message": "Please explicitly confirm before placing this order.",
    }



def place_order(
    db: Session,
    user,
    confirmation_id: str,
    high_value_confirmation: bool = False,
):
    try:
        confirmation_uuid = UUID(confirmation_id)
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(
            status_code=400,
            detail="Invalid confirmation ID",
        )

    confirmation = db.scalar(
        select(OrderConfirmation)
        .where(
            OrderConfirmation.id == confirmation_uuid,
            OrderConfirmation.user_id == user.id,
        )
        .with_for_update()
    )

    if confirmation is None:
        raise HTTPException(
            status_code=404,
            detail="Confirmation not found",
        )

    now = datetime.now(timezone.utc)

    if confirmation.used_at is not None:
        raise HTTPException(
            status_code=409,
            detail="This confirmation has already been used",
        )

    expires_at = confirmation.expires_at

    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if expires_at <= now:
        raise HTTPException(
            status_code=400,
            detail="Confirmation has expired. Preview your order again.",
        )

    cart = load_active_cart(db, user, lock=True)

    if cart.id != confirmation.cart_id:
        raise HTTPException(
            status_code=400,
            detail="Cart has changed. Preview your order again.",
        )

    restaurant, total = validate_cart(db, cart, user)

    current_snapshot = create_cart_snapshot(cart, total)

    if current_snapshot != confirmation.cart_snapshot:
        raise HTTPException(
            status_code=400,
            detail="Cart contents or prices changed. Preview your order again.",
        )

    # Additional confirmation for orders above ₹2,000.
    if total > HIGH_VALUE_ORDER_THRESHOLD:

        if confirmation.initial_confirmation_at is None:

            if high_value_confirmation:
                raise HTTPException(
                    status_code=400,
                    detail="Initial order confirmation must happen first.",
                )

            confirmation.initial_confirmation_at = now
            db.flush()

            return {
                "requires_high_value_confirmation": True,
                "confirmation_id": str(confirmation.id),
                "total": total,
                "message": (
                    "This order exceeds ₹2,000. "
                    "Please obtain a separate explicit confirmation "
                    "before placing it."
                ),
            }

        if not high_value_confirmation:
            return {
                "requires_high_value_confirmation": True,
                "confirmation_id": str(confirmation.id),
                "total": total,
                "message": (
                    "A separate high-value order confirmation is required."
                ),
            }

    eta_minutes = calculate_eta(cart, user, restaurant)

    order = Order(
        user_id=user.id,
        restaurant_id=restaurant.id,
        confirmation_id=confirmation.id,
        total_amount=total,
        status="placed",
        eta_minutes=eta_minutes,
    )

    for item in cart.items:
        order.items.append(
            OrderItem(
                dish_id=item.dish_id,
                dish_name=item.dish.name,
                unit_price=item.dish.price,
                quantity=item.quantity,
            )
        )

    db.add(order)

    confirmation.used_at = now
    cart.status = "ordered"

    db.flush()

    return {
        "order_id": str(order.id),
        "status": order.status,
        "restaurant": restaurant.name,
        "total": total,
        "eta_minutes": eta_minutes,
        "message": "Order placed successfully",
    }


# --------------------------------------------------
# Order lifecycle simulator
# --------------------------------------------------

SIMULATOR_STAGES = [
    (10, "accepted"),
    (20, "preparing"),
    (40, "out_for_delivery"),
    (60, "delivered"),
]


def advance_order_status(db: Session, order: Order):
    """
    Advance order status based on elapsed time.
    One complete simulated delivery takes 60 seconds.
    """

    if order.status in ("cancelled", "delivered"):
        return order

    created_at = order.created_at

    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)

    elapsed_seconds = (
        datetime.now(timezone.utc) - created_at
    ).total_seconds()

    restaurant = db.get(Restaurant, order.restaurant_id)

    # A closed restaurant cannot accept a placed order.
    if order.status == "placed":
        if restaurant is None or not restaurant.is_open:
            return order

    new_status = "placed"

    for threshold, status in SIMULATOR_STAGES:
        if elapsed_seconds >= threshold:
            new_status = status

    # Never move an order backwards.
    status_order = {
        "placed": 0,
        "accepted": 1,
        "preparing": 2,
        "out_for_delivery": 3,
        "delivered": 4,
    }

    if status_order.get(new_status, 0) > status_order.get(
        order.status, 0
    ):
        order.status = new_status
        db.flush()

    return order


def track_order(db: Session, user, order_id: str):
    """Track an order belonging to the authenticated user."""

    try:
        order_uuid = UUID(str(order_id))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(
            status_code=400,
            detail="Invalid order ID",
        )

    order = db.scalar(
        select(Order).where(
            Order.id == order_uuid,
            Order.user_id == user.id,
        )
    )

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="Order not found",
        )

    advance_order_status(db, order)
    db.commit()

    return {
        "order_id": str(order.id),
        "status": order.status,
        "total_amount": str(order.total_amount),
        "eta_minutes": order.eta_minutes,
    }


def cancel_order(db: Session, user, order_id: str):
    """Cancel an order before preparation starts."""

    try:
        order_uuid = UUID(str(order_id))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(
            status_code=400,
            detail="Invalid order ID",
        )

    order = db.scalar(
        select(Order)
        .where(
            Order.id == order_uuid,
            Order.user_id == user.id,
        )
        .with_for_update()
    )

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="Order not found",
        )

    # Update the status before deciding whether cancellation is allowed.
    advance_order_status(db, order)

    if order.status not in ("placed", "accepted"):
        raise HTTPException(
            status_code=400,
            detail="Order cannot be cancelled after preparation starts",
        )

    order.status = "cancelled"
    db.commit()

    return {
        "order_id": str(order.id),
        "status": order.status,
        "message": "Order cancelled successfully",
    }

def get_order_history(db: Session, user):
    """Return order history for the authenticated user only."""

    results = db.execute(
        select(Order, Restaurant.name)
        .join(Restaurant, Restaurant.id == Order.restaurant_id)
        .where(Order.user_id == user.id)
        .options(selectinload(Order.items))
        .order_by(Order.created_at.desc())
    ).all()

    orders = []

    for order, restaurant_name in results:
        # Keep the displayed status in sync with the existing simulator.
        advance_order_status(db, order)

        orders.append({
            "order_id": str(order.id),
            "restaurant": restaurant_name,
            "status": order.status,
            "total_amount": str(order.total_amount),
            "eta_minutes": order.eta_minutes,
            "created_at": order.created_at.isoformat(),
            "items": [
                {
                    "dish_name": item.dish_name,
                    "quantity": item.quantity,
                    "unit_price": str(item.unit_price),
                    "subtotal": str(item.unit_price * item.quantity),
                }
                for item in order.items
            ],
        })

    db.commit()
    return orders
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import Cart, CartItem, Dish, Restaurant
from app.services.safety_service import is_dish_safe


def get_or_create_cart(db: Session, user):
    cart = db.scalar(
        select(Cart)
        .where(
            Cart.user_id == user.id,
            Cart.status == "active",
        )
        .options(selectinload(Cart.items))
    )

    if cart:
        return cart

    cart = Cart(user_id=user.id, status="active")
    db.add(cart)
    db.flush()

    return cart


def add_to_cart(
    db: Session,
    user,
    dish_id: str,
    quantity: int = 1,
):
    if quantity < 1 or quantity > 20:
        raise HTTPException(
            status_code=400,
            detail="Quantity must be between 1 and 20",
        )

    dish = db.get(Dish, dish_id)

    if dish is None:
        raise HTTPException(status_code=404, detail="Dish not found")

    restaurant = db.get(Restaurant, dish.restaurant_id)

    if restaurant is None or not restaurant.is_open:
        raise HTTPException(
            status_code=400,
            detail="Restaurant is currently closed",
        )

    if not is_dish_safe(dish, user):
        raise HTTPException(
            status_code=400,
            detail="This dish violates your dietary or allergen restrictions",
        )

    cart = get_or_create_cart(db, user)

    if cart.restaurant_id and cart.restaurant_id != dish.restaurant_id:
        raise HTTPException(
            status_code=400,
            detail="Your cart already contains items from another restaurant",
        )

    existing_item = next(
        (item for item in cart.items if item.dish_id == dish_id),
        None,
    )

    new_quantity = (
        existing_item.quantity + quantity if existing_item else quantity
    )

    if new_quantity > 20:
        raise HTTPException(
            status_code=400,
            detail="Maximum quantity per dish is 20",
        )

    current_total = sum(
        (
            item.dish.price * item.quantity
            for item in cart.items
        ),
        Decimal("0"),
    )

    additional_cost = dish.price * quantity
    new_total = current_total + additional_cost

    if new_total > user.budget:
        raise HTTPException(
            status_code=400,
            detail=f"Adding this dish exceeds your budget of ₹{user.budget}",
        )

    if existing_item:
        existing_item.quantity = new_quantity
    else:
        cart.items.append(
            CartItem(
                dish_id=dish.id,
                quantity=quantity,
            )
        )

    cart.restaurant_id = dish.restaurant_id

    db.flush()

    return view_cart(db, user)


def view_cart(db: Session, user):
    cart = db.scalar(
        select(Cart)
        .where(
            Cart.user_id == user.id,
            Cart.status == "active",
        )
        .options(
            selectinload(Cart.items).selectinload(CartItem.dish)
        )
    )

    if cart is None:
        return {
            "items": [],
            "total": Decimal("0"),
            "restaurant_id": None,
        }

    items = []
    total = Decimal("0")

    for item in cart.items:
        price = item.dish.price
        subtotal = price * item.quantity
        total += subtotal

        items.append({
            "dish_id": item.dish_id,
            "name": item.dish.name,
            "quantity": item.quantity,
            "unit_price": price,
            "subtotal": subtotal,
        })

    return {
        "cart_id": str(cart.id),
        "restaurant_id": cart.restaurant_id,
        "items": items,
        "total": total,
        "budget": user.budget,
        "remaining_budget": user.budget - total,
    }


def clear_cart(db: Session, user):
    """Remove all items from the user's active cart."""

    cart = db.scalar(
        select(Cart)
        .where(
            Cart.user_id == user.id,
            Cart.status == "active",
        )
        .options(selectinload(Cart.items))
    )

    if cart is None:
        return {
            "items": [],
            "total": Decimal("0"),
            "restaurant_id": None,
            "message": "Cart is already empty.",
        }

    # Delete existing cart items.
    for item in list(cart.items):
        db.delete(item)

    cart.restaurant_id = None

    db.flush()
    db.expire(cart, ["items"])

    result = view_cart(db, user)
    result["message"] = "Cart cleared successfully."

    return result

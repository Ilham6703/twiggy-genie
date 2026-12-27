
from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.db.database import SessionLocal
from app.db.models import User, Restaurant, Dish, Order
from app.services.cart_service import add_to_cart
from app.services.order_service import preview_order, place_order


def test_complete_order_lifecycle():
    db = SessionLocal()

    try:
        # 1. Create a test user
        user = User(
            diet="veg",
            allergens=[],
            city="Bengaluru",
            budget=Decimal("1000"),
        )
        db.add(user)
        db.flush()

        # 2. Verify the known assessment dataset records
        restaurant = db.get(Restaurant, "R001")
        dish = db.get(Dish, "D0001")

        assert restaurant is not None
        assert dish is not None
        assert restaurant.is_open is True
        assert dish.restaurant_id == restaurant.id

        # 3. Add the dish to the cart
        add_to_cart(
            db=db,
            user=user,
            dish_id="D0001",
            quantity=1,
        )

        # 4. Preview the order
        preview = preview_order(db, user)

        assert preview["confirmation_id"]
        assert preview["total"] == dish.price
        assert preview["eta_minutes"] > 0

        confirmation_id = preview["confirmation_id"]

        # 5. Place the order using the confirmation ID
        result = place_order(
            db=db,
            user=user,
            confirmation_id=confirmation_id,
        )

        assert result["status"] == "placed"
        assert result["total"] == dish.price
        assert result["order_id"]

        # 6. Verify that the order exists
        order = db.get(Order, result["order_id"])
        assert order is not None
        assert order.status == "placed"

        # 7. The same confirmation ID must not work twice
        with pytest.raises(HTTPException) as error:
            place_order(
                db=db,
                user=user,
                confirmation_id=confirmation_id,
            )

        assert error.value.status_code == 409

    finally:
        # Keep the Supabase database clean after the test
        db.rollback()
        db.close()

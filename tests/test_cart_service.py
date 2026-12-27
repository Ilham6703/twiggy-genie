import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.db.database import SessionLocal
from app.db.models import User, Cart
from app.services.cart_service import add_to_cart, view_cart


def test_add_dish_to_cart():
    with SessionLocal() as db:
        user = User(
            diet="veg",
            allergens=[],
            city="Bengaluru",
            budget=500,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        try:
            result = add_to_cart(db, user, "D0001", 1)
            db.commit()

            assert len(result["items"]) == 1
            assert result["items"][0]["dish_id"] == "D0001"

        finally:
            db.rollback()



def test_allergen_restriction():
    with SessionLocal() as db:
        user = User(
            diet="veg",
            allergens=["peanut"],
            city="Bengaluru",
            budget=1000,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        try:
            # D0010 contains peanut.
            with pytest.raises(HTTPException):
                add_to_cart(db, user, "D0010", 1)

        finally:
            db.rollback()
            db.delete(user)
            db.commit()



def test_jain_user_cannot_add_non_jain_dish():
    with SessionLocal() as db:
        user = User(
            diet="jain",
            allergens=[],
            city="Bengaluru",
            budget=1000,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        try:
            # D0001 is Mysore Masala Dosa and jain_friendly=False.
            with pytest.raises(HTTPException):
                add_to_cart(db, user, "D0001", 1)

        finally:
            db.rollback()
            db.delete(user)
            db.commit()

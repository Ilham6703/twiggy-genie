from sqlalchemy import select

from app.db.database import SessionLocal
from app.db.models import Restaurant, Dish
from app.services.restaurant_service import (
    search_restaurants,
    get_restaurant_menu,
)


def test_search_restaurants():
    with SessionLocal() as db:
        results = search_restaurants(db, "Bengaluru")

        assert len(results) > 0
        assert all(r.is_open for r in results)


def test_get_restaurant_menu():
    with SessionLocal() as db:
        result = get_restaurant_menu(db, "R001")

        assert result is not None
        assert len(result["dishes"]) > 0
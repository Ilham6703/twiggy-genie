
import csv
from decimal import Decimal
from pathlib import Path

from sqlalchemy import func, select

from app.db.database import Base, engine, SessionLocal
from app.db.models import Restaurant, Dish


DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def parse_bool(value: str) -> bool:
    return value.strip().lower() in {"true", "1", "yes"}


def parse_allergens(value: str) -> list[str]:
    return [
        allergen.strip().lower()
        for allergen in value.split(";")
        if allergen.strip()
    ]


def load_restaurants(session):
    file_path = DATA_DIR / "restaurants.csv"

    with file_path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        for row in reader:
            restaurant = Restaurant(
                id=row["id"],
                name=row["name"],
                city=row["city"],
                cuisine=row["cuisine"],
                description=row["description"],
                lat=float(row["lat"]),
                lng=float(row["lng"]),
                rating=float(row["rating"]),
                open_hours=row["open_hours"],
                is_open=parse_bool(row["is_open"]),
                price_band=int(row["price_band"]),
            )

            session.merge(restaurant)

    print("Restaurant data loaded.")


def load_dishes(session):
    file_path = DATA_DIR / "dishes.csv"

    with file_path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        for row in reader:
            dish = Dish(
                id=row["id"],
                restaurant_id=row["restaurant_id"],
                name=row["name"],
                veg_type=row["veg_type"],
                jain_friendly=parse_bool(row["jain_friendly"]),
                spice_level=int(row["spice_level"]),
                allergens=parse_allergens(row["allergens"]),
                price=Decimal(row["price"]),
                prep_minutes=int(row["prep_minutes"]),
                rating=float(row["rating"]),
            )

            session.merge(dish)

    print("Dish data loaded.")


def seed_database():
    # Create tables if they do not already exist
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as session:
        try:
            load_restaurants(session)
            load_dishes(session)

            session.commit()

            restaurant_count = session.scalar(
                select(func.count()).select_from(Restaurant)
            )

            dish_count = session.scalar(
                select(func.count()).select_from(Dish)
            )

            print("\nDatabase seeding completed!")
            print(f"Restaurants: {restaurant_count}")
            print(f"Dishes: {dish_count}")

        except Exception:
            session.rollback()
            raise


if __name__ == "__main__":
    seed_database()

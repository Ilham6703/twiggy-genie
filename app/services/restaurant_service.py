
from collections import defaultdict
from math import radians, sin, cos, sqrt, atan2

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy import select, func

from app.db.models import Restaurant, Dish
from app.services.safety_service import is_dish_safe


# Fallback coordinates when the user has not supplied delivery coordinates.
CITY_COORDINATES = {
    "bengaluru": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "chennai": (13.0827, 80.2707),
    "pune": (18.5204, 73.8567),
}

AVERAGE_DELIVERY_SPEED_KMH = 25


def calculate_distance_km(lat1, lon1, lat2, lon2):
    """Calculate distance between two coordinates using Haversine formula."""
    earth_radius_km = 6371

    lat1, lon1, lat2, lon2 = map(
        radians, [lat1, lon1, lat2, lon2]
    )

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        sin(dlat / 2) ** 2
        + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    )

    return 2 * earth_radius_km * atan2(
        sqrt(a), sqrt(1 - a)
    )


def calculate_restaurant_eta(restaurant, dishes, user):
    """Preparation time plus estimated distance-based travel time."""

    if not dishes:
        return None

    prep_time = max(dish.prep_minutes for dish in dishes)

    destination_lat = getattr(user, "delivery_lat", None) if user else None
    destination_lng = getattr(user, "delivery_lng", None) if user else None

    if destination_lat is None or destination_lng is None:
        coordinates = CITY_COORDINATES.get(
            restaurant.city.lower()
        )

        if not coordinates:
            return prep_time

        destination_lat, destination_lng = coordinates

    distance = calculate_distance_km(
        restaurant.lat,
        restaurant.lng,
        destination_lat,
        destination_lng,
    )

    travel_time = (
        distance / AVERAGE_DELIVERY_SPEED_KMH
    ) * 60

    return round(prep_time + travel_time)


def search_restaurants(
    db: Session,
    city: str,
    cuisine: str | None = None,
    restaurant_name: str | None = None,
    only_open: bool = True,
    user=None,
    veg_only: bool = False,
    min_price_band: int | None = None,
    max_price_band: int | None = None,
    min_rating: float | None = None,
    max_eta_minutes: int | None = None,
):
    """
    Search restaurants using location, cuisine, availability,
    dietary compatibility, price, rating and estimated delivery time.
    """

    query = select(Restaurant).where(
        Restaurant.city.ilike(city.strip())
    )

    if cuisine:
        query = query.where(
            Restaurant.cuisine.ilike(f"%{cuisine.strip()}%")
        )

    if restaurant_name:
        query = query.where(
            func.lower(Restaurant.name) == restaurant_name.strip().lower()
        )

    if only_open:
        query = query.where(Restaurant.is_open.is_(True))

    if min_price_band is not None:
        query = query.where(
            Restaurant.price_band >= min_price_band
        )

    if max_price_band is not None:
        query = query.where(
            Restaurant.price_band <= max_price_band
        )

    if min_rating is not None:
        query = query.where(
            Restaurant.rating >= min_rating
        )

    restaurants = db.scalars(
        query.order_by(Restaurant.rating.desc())
    ).all()

    if not restaurants:
        return []

    restaurant_ids = [r.id for r in restaurants]

    # Fetch dishes in one query instead of querying once per restaurant.
    dish_query = select(Dish).where(
        Dish.restaurant_id.in_(restaurant_ids)
    )

    all_dishes = db.scalars(dish_query).all()

    dishes_by_restaurant = defaultdict(list)

    for dish in all_dishes:
        dishes_by_restaurant[dish.restaurant_id].append(dish)

    results = []

    for restaurant in restaurants:
        dishes = dishes_by_restaurant[restaurant.id]

# Restaurant discovery should not depend on dietary compatibility.
# get_restaurant_menu() applies the actual dietary and allergen filters.
        if user is None and veg_only:
            dishes = [
                dish for dish in dishes
                if dish.veg_type == "veg"
            ]


        eta = calculate_restaurant_eta(
            restaurant, dishes, user
        )

        if (
            max_eta_minutes is not None
            and eta is not None
            and eta > max_eta_minutes
        ):
            continue

        results.append(restaurant)

    return results


def get_restaurant_menu(
    db: Session,
    restaurant_id: str,
    user=None,
):
    restaurant = db.get(Restaurant, restaurant_id)

    if restaurant is None:
        return None

    dishes = db.scalars(
        select(Dish).where(
            Dish.restaurant_id == restaurant_id
        )
    ).all()

    if user:
        dishes = [
            dish for dish in dishes
            if is_dish_safe(dish, user)
        ]

    return {
        "restaurant": restaurant,
        "dishes": dishes,
    }

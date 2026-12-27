
from contextvars import ContextVar
from uuid import UUID
from decimal import Decimal

from sqlalchemy import select
from app.db.models import Dish
from app.services.restaurant_service import calculate_restaurant_eta
from app.services.safety_service import is_dish_safe

import jwt
from fastapi.encoders import jsonable_encoder
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from mcp.server.fastmcp import FastMCP

from app.core.config import settings
from app.db.database import SessionLocal
from app.db.models import User, Order
from app.services.restaurant_service import (
    search_restaurants as search_restaurants_service,
    get_restaurant_menu,
)
from app.services.cart_service import (
    add_to_cart as add_to_cart_service,
    view_cart as view_cart_service,
)

from app.services.order_service import (
    preview_order as preview_order_service,
    place_order as place_order_service,
    track_order as track_order_service,
    cancel_order as cancel_order_service,
)


# Holds the authenticated user ID for the current MCP request.
current_user_id: ContextVar[UUID | None] = ContextVar(
    "current_user_id",
    default=None,
)


class BearerAuthMiddleware:
    """Validate the JWT bearer token on every MCP HTTP request."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        authorization = headers.get(b"authorization", b"").decode()

        if not authorization.startswith("Bearer "):
            response = JSONResponse(
                {"detail": "Bearer token required"},
                status_code=401,
            )
            await response(scope, receive, send)
            return

        token = authorization.removeprefix("Bearer ").strip()

        try:
            payload = jwt.decode(
                token,
                settings.JWT_SECRET_KEY,
                algorithms=[settings.JWT_ALGORITHM],
            )
            user_id = UUID(payload["sub"])
        except (jwt.InvalidTokenError, KeyError, ValueError):
            response = JSONResponse(
                {"detail": "Invalid or expired token"},
                status_code=401,
            )
            await response(scope, receive, send)
            return

        token_handle = current_user_id.set(user_id)

        try:
            await self.app(scope, receive, send)
        finally:
            current_user_id.reset(token_handle)


def get_authenticated_user(db):
    user_id = current_user_id.get()

    if user_id is None:
        raise ValueError("Authentication required")

    user = db.get(User, user_id)

    if user is None:
        raise ValueError("Authenticated user does not exist")

    return user


def restaurant_to_dict(restaurant):
    return {
        "id": restaurant.id,
        "name": restaurant.name,
        "city": restaurant.city,
        "cuisine": restaurant.cuisine,
        "rating": restaurant.rating,
        "is_open": restaurant.is_open,
        "price_band": restaurant.price_band,
    }


mcp = FastMCP(
    name="Twiggy Genie",
    instructions=(
        "You are Twiggy Genie, a food ordering assistant. "
        "Use the available tools to search restaurants, check menus, "
        "manage carts and orders. Never claim an order is placed "
        "until place_order succeeds. Always preview and obtain "
        "explicit user confirmation before placing an order."
    ),
    streamable_http_path="/",
)



@mcp.tool()
def search_restaurants(
    city: str,
    cuisine: str | None = None,
) -> list[dict]:
    """Search open restaurants with user dietary and allergen restrictions."""

    with SessionLocal() as db:
        user = get_authenticated_user(db)

        if city.strip().lower() != user.city.strip().lower():
            raise ValueError(
                "You can only search in your profile city"
            )

        restaurants = search_restaurants_service(
            db=db,
            city=user.city,
            cuisine=cuisine,
            only_open=True,
            user=user,
        )

        return [
            {
                **restaurant_to_dict(r),
                "eta_minutes": calculate_restaurant_eta(
                    r,
                    [
                        d for d in db.scalars(
                            select(Dish).where(
                                Dish.restaurant_id == r.id
                            )
                        ).all()
                        if is_dish_safe(d, user)
                    ],
                    user,
                ),
            }
            for r in restaurants
        ]



@mcp.tool()
def get_menu(restaurant_id: str) -> dict:
    """Get a restaurant menu filtered by the user's dietary and allergen profile."""

    with SessionLocal() as db:
        user = get_authenticated_user(db)

        result = get_restaurant_menu(
            db=db,
            restaurant_id=restaurant_id,
            user=user,
        )

        if result is None:
            raise ValueError("Restaurant not found")

        return jsonable_encoder({
            "restaurant": restaurant_to_dict(result["restaurant"]),
            "dishes": [
                {
                    "id": dish.id,
                    "name": dish.name,
                    "veg_type": dish.veg_type,
                    "jain_friendly": dish.jain_friendly,
                    "allergens": dish.allergens,
                    "price": dish.price,
                    "prep_minutes": dish.prep_minutes,
                    "rating": dish.rating,
                }
                for dish in result["dishes"]
            ],
        })


@mcp.tool()
def add_to_cart(
    dish_id: str,
    quantity: int = 1,
) -> dict:
    """Add a dish to the authenticated user's cart."""

    with SessionLocal() as db:
        user = get_authenticated_user(db)

        try:
            result = add_to_cart_service(
                db=db,
                user=user,
                dish_id=dish_id,
                quantity=quantity,
            )
            db.commit()
            return jsonable_encoder(result)
        except Exception:
            db.rollback()
            raise


@mcp.tool()
def view_cart() -> dict:
    """View the authenticated user's current cart."""

    with SessionLocal() as db:
        user = get_authenticated_user(db)
        return jsonable_encoder(view_cart_service(db, user))


@mcp.tool()
def preview_order() -> dict:
    """Preview the cart and generate a confirmation ID."""

    with SessionLocal() as db:
        user = get_authenticated_user(db)

        try:
            result = preview_order_service(db, user)
            db.commit()
            return jsonable_encoder(result)
        except Exception:
            db.rollback()
            raise


@mcp.tool()
def place_order(
    confirmation_id: str,
    high_value_confirmation: bool = False,
) -> dict:
    """Place an order after the required user confirmations."""

    with SessionLocal() as db:
        user = get_authenticated_user(db)

        try:
            result = place_order_service(
                db=db,
                user=user,
                confirmation_id=confirmation_id,
                high_value_confirmation=high_value_confirmation,
            )
            db.commit()
            return jsonable_encoder(result)
        except Exception:
            db.rollback()
            raise


@mcp.tool()
def track_order(order_id: str) -> dict:
    """Track the current status of the user's order."""

    with SessionLocal() as db:
        user = get_authenticated_user(db)

        return track_order_service(
            db,
            user,
            order_id,
        )


@mcp.tool()
def cancel_order(order_id: str) -> dict:
    """Cancel an order before preparation starts."""

    with SessionLocal() as db:
        user = get_authenticated_user(db)

        return cancel_order_service(
            db,
            user,
            order_id,
        )


# Starlette application mounted by FastAPI.
mcp_http_app = BearerAuthMiddleware(
    mcp.streamable_http_app()
)

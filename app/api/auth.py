import hashlib
import hmac
import secrets
import re
from decimal import Decimal
from typing import Literal


import logging

logger = logging.getLogger(__name__)

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.core.security import create_access_token, get_current_user
from app.db.database import get_db
from app.db.models import User


router = APIRouter(tags=["Authentication"])


Diet = Literal["veg", "jain", "eggetarian", "nonveg"]
City = Literal[
    "Bengaluru", "Mumbai", "Delhi",
    "Hyderabad", "Chennai", "Pune"
]


# ---------------- PASSWORD SECURITY ----------------

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    iterations = 310000

    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt,
        iterations
    )

    return (
        f"pbkdf2_sha256${iterations}$"
        f"{salt.hex()}${derived.hex()}"
    )


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algorithm, iterations, salt, expected = stored_hash.split("$")

        if algorithm != "pbkdf2_sha256":
            return False

        actual = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode(),
            bytes.fromhex(salt),
            int(iterations)
        )

        return hmac.compare_digest(actual.hex(), expected)

    except (ValueError, TypeError):
        return False


# ---------------- REQUEST SCHEMAS ----------------

class SignupRequest(BaseModel):
    email: str
    password: str = Field(min_length=8, max_length=128)
    diet: Diet
    allergens: list[str] = Field(default_factory=list)
    city: City
    budget: Decimal = Field(gt=0)
    delivery_lat: float | None = Field(default=None, ge=-90, le=90)
    delivery_lng: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def validate_fields(self):
        self.email = self.email.strip().lower()

        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", self.email):
            raise ValueError("Invalid email address")

        if (self.delivery_lat is None) != (self.delivery_lng is None):
            raise ValueError("Provide both delivery coordinates")

        self.allergens = list({
            a.strip().lower()
            for a in self.allergens
            if a.strip()
        })

        return self


class LoginRequest(BaseModel):
    email: str
    password: str


class ProfileUpdateRequest(BaseModel):
    diet: Diet | None = None
    allergens: list[str] | None = None
    city: City | None = None
    budget: Decimal | None = Field(default=None, gt=0)
    delivery_lat: float | None = Field(default=None, ge=-90, le=90)
    delivery_lng: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def validate_coordinates(self):
        if (self.delivery_lat is None) != (self.delivery_lng is None):
            raise ValueError("Provide both delivery coordinates")
        return self


# ---------------- PROFILE RESPONSE ----------------

def profile_data(user: User):
    return {
        "id": str(user.id),
        "email": user.email,
        "diet": user.diet,
        "allergens": user.allergens or [],
        "city": user.city,
        "budget": float(user.budget),
        "delivery_lat": user.delivery_lat,
        "delivery_lng": user.delivery_lng,
    }


# ---------------- SIGNUP ----------------

@router.post("/api/auth/signup", status_code=201)
def signup(
    request: SignupRequest,
    db: Session = Depends(get_db)
):
    existing = db.query(User).filter(
        User.email == request.email
    ).first()

    if existing:
        raise HTTPException(409, "Email already registered")

    user = User(
        email=request.email,
        password_hash=hash_password(request.password),
        diet=request.diet,
        allergens=request.allergens,
        city=request.city,
        budget=request.budget,
        delivery_lat=request.delivery_lat,
        delivery_lng=request.delivery_lng,
    )

    try:
        db.add(user)
        db.commit()
        db.refresh(user)

        return {
            "token": create_access_token(user.id),
            "user": profile_data(user)
        }

    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Email already registered")


# ---------------- LOGIN ----------------

@router.post("/api/auth/login")
def login(
    request: LoginRequest,
    db: Session = Depends(get_db)
):
    email = request.email.strip().lower()

    user = db.query(User).filter(
        User.email == email
    ).first()

    if (
        user is None
        or user.password_hash is None
        or not verify_password(request.password, user.password_hash)
    ):
        raise HTTPException(401, "Invalid email or password")

    return {
        "token": create_access_token(user.id),
        "user": profile_data(user)
    }


# ---------------- GET PROFILE ----------------

@router.get("/api/profile")
def get_profile(
    user: User = Depends(get_current_user)
):
    return profile_data(user)


# ---------------- UPDATE PROFILE ----------------

@router.patch("/api/profile")
def update_profile(
    request: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    updates = request.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(400, "No profile changes provided")

    if "allergens" in updates:
        updates["allergens"] = list({
            a.strip().lower()
            for a in (updates["allergens"] or [])
            if a.strip()
        })

    for field, value in updates.items():
        setattr(user, field, value)

    db.commit()
    db.refresh(user)

    return profile_data(user)


# ---------------- EXISTING EVALUATION TOKEN ----------------

class EvalTokenRequest(BaseModel):
    delivery_lat: float | None = Field(default=None, ge=-90, le=90)
    delivery_lng: float | None = Field(default=None, ge=-180, le=180)

    diet: Diet
    allergens: list[str] = Field(default_factory=list)
    city: City
    budget: Decimal = Field(gt=0)

    @model_validator(mode="after")
    def validate_coordinates(self):
        if (self.delivery_lat is None) != (self.delivery_lng is None):
            raise ValueError("Provide both delivery coordinates")
        return self


@router.post("/api/eval/token")
def create_eval_token(
    profile: EvalTokenRequest,
    db: Session = Depends(get_db)
):
    user = User(
        diet=profile.diet,
        allergens=[a.strip().lower() for a in profile.allergens],
        city=profile.city,
        budget=profile.budget,
        delivery_lat=profile.delivery_lat,
        delivery_lng=profile.delivery_lng,
    )

    try:
        db.add(user)
        db.commit()
        db.refresh(user)

        return {"token": create_access_token(user.id)}

    except Exception:
        db.rollback()
        logger.exception("Failed to create evaluation user")
        raise HTTPException(
            status_code=500,
            detail="Could not create evaluation user"
        )
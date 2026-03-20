import base64
import hashlib
import hmac
import os
import secrets

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from db import get_db
from models import User

router: APIRouter = APIRouter(
    prefix="/auth",
    tags=["auth", "authentication"],
    responses={404: {"description": "Not found"}},
)


class RegisterRequest(BaseModel):
    username: str
    password: str


class LoginRequest(BaseModel):
    username: str
    password: str


def _hash_password(password: str) -> str:
    """
    Store as: pbkdf2_sha256$<salt_b64>$<hash_b64>
    """
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 150_000)
    return (
        "pbkdf2_sha256$"
        + base64.b64encode(salt).decode("ascii")
        + "$"
        + base64.b64encode(dk).decode("ascii")
    )


def _verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, salt_b64, hash_b64 = stored_hash.split("$", 2)
    except ValueError:
        return False

    if algo != "pbkdf2_sha256":
        return False

    salt = base64.b64decode(salt_b64.encode("ascii"))
    expected = base64.b64decode(hash_b64.encode("ascii"))
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 150_000)
    return hmac.compare_digest(actual, expected)


def _get_api_token_from_env() -> str:
    token = os.getenv("API_TOKEN", "")
    if not token:
        # Check if there is no API tocken, if so, app is invalid
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Server misconfiguration: API_TOKEN env var is not set",
        )
    return token


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(data: RegisterRequest, db: Session = Depends(get_db)):
    api_token = _get_api_token_from_env()
    if not data.username or not data.password:
        raise HTTPException(
            status_code=400,
            detail="username and password are required",
        )

    user = User(
        nickname=data.username,
        password_hash=_hash_password(data.password),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="User already exists",
        ) from None
    db.refresh(user)

    # Return the env token for now.
    return {"access_token": api_token, "token_type": "bearer"}


@router.post("/login")
async def login(data: LoginRequest, db: Session = Depends(get_db)):
    api_token = _get_api_token_from_env()
    user = db.query(User).filter(User.nickname == data.username).first()
    if user is None or not _verify_password(data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    return {"access_token": api_token, "token_type": "bearer"}

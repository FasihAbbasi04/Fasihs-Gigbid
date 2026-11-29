from __future__ import annotations

from fastapi import APIRouter, HTTPException

from apps.api.auth import service as auth
from apps.api.schemas import LoginRequest, RegisterRequest, TokenResponse
from apps.api.services import CurrentUser

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest) -> TokenResponse:
    user = auth.authenticate(body.username, body.password)
    if not user:
        raise HTTPException(status_code=401, detail="Wrong username or password.")
    return TokenResponse(token=auth.issue_token(user["username"]), user=user)


@router.post("/register", response_model=TokenResponse)
def register(body: RegisterRequest) -> TokenResponse:
    try:
        user = auth.create_user(body.username, body.password, body.display_name)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return TokenResponse(token=auth.issue_token(user["username"]), user=user)


@router.get("/me")
def me(user_id: str = CurrentUser) -> dict:
    return {"user": auth.get_user(user_id), "settings": auth.get_settings(user_id)}

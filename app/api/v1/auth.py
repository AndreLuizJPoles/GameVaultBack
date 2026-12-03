from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.cookies import clear_auth_cookies, set_auth_cookies
from app.core.rate_limit import enforce_auth_rate_limit
from app.db.session import get_db
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResetPasswordRequest,
    VerifyEmailRequest,
)
from app.schemas.user import UserOut
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, dependencies=[Depends(enforce_auth_rate_limit)])
async def register(
    payload: RegisterRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    service = AuthService(db)
    user, access, refresh = await service.register(payload)
    set_auth_cookies(response, access_token=access, refresh_token=refresh)
    return user


@router.post("/login", response_model=UserOut, dependencies=[Depends(enforce_auth_rate_limit)])
async def login(
    payload: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    service = AuthService(db)
    user, access, refresh = await service.login(payload)
    set_auth_cookies(response, access_token=access, refresh_token=refresh)
    return user


@router.post("/logout", response_model=MessageResponse, dependencies=[Depends(enforce_auth_rate_limit)])
async def logout(response: Response) -> MessageResponse:
    clear_auth_cookies(response)
    return MessageResponse(detail="Logged out")


@router.post("/refresh", response_model=UserOut, dependencies=[Depends(enforce_auth_rate_limit)])
async def refresh(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    settings = get_settings()
    refresh_token = request.cookies.get(settings.refresh_cookie_name)
    service = AuthService(db)
    user, access, new_refresh = await service.refresh(refresh_token)
    set_auth_cookies(response, access_token=access, refresh_token=new_refresh)
    return user


@router.get("/me", response_model=UserOut)
async def me(current_user: UserOut = Depends(get_current_user)) -> UserOut:
    return current_user


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
async def forgot_password(
    payload: ForgotPasswordRequest,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    service = AuthService(db)
    await service.forgot_password(payload.email)
    return MessageResponse(detail="If that email exists, a reset link was sent")


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
async def reset_password(
    payload: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    service = AuthService(db)
    await service.reset_password(token=payload.token, new_password=payload.new_password)
    return MessageResponse(detail="Password updated successfully")


@router.post(
    "/verify-email",
    response_model=UserOut,
    dependencies=[Depends(enforce_auth_rate_limit)],
)
async def verify_email(
    payload: VerifyEmailRequest,
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    service = AuthService(db)
    return await service.verify_email(payload.token)

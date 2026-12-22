from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.infrastructure.database import get_session
from app.modules.identity.dtos.auth import (
    ChangePasswordRequest,
    LoginRequest,
    MicrosoftSsoRequest,
    TokenResponse,
    UserOut,
)
from app.modules.identity.models import User
from app.modules.identity.services.auth_service import AuthService
from app.modules.identity.services.sso_service import SsoService

router = APIRouter(prefix="/auth", tags=["identity"])
_bearer = HTTPBearer(auto_error=False)


@router.post("/login", response_model=TokenResponse)
async def login(
    body: LoginRequest, request: Request, session: AsyncSession = Depends(get_session)
):
    # Sau reverse proxy, uvicorn (--proxy-headers) đã thay bằng IP thật của client.
    client_ip = request.client.host if request.client else "unknown"
    token, user = await AuthService(session).login(
        body.username, body.password, client_ip, expected_role=body.expected_role
    )
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/sso/microsoft", response_model=TokenResponse)
async def login_microsoft(body: MicrosoftSsoRequest, session: AsyncSession = Depends(get_session)):
    """Đổi `id_token` Microsoft (đã kiểm ở backend) lấy JWT nội bộ. Không tự tạo tài khoản."""
    token, user = await SsoService(session).login_microsoft(
        body.id_token, expected_role=body.expected_role
    )
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)):
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    creds: HTTPAuthorizationCredentials = Depends(_bearer),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    """Thu hồi token hiện tại (denylist `jti` trên Redis tới hết hạn của token)."""
    await AuthService(session).logout(creds.credentials)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    body: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    await AuthService(session).change_password(user, body.current_password, body.new_password)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

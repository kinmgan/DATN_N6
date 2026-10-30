from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel

from app.api.schemas import ORMModel
from app.core.enums import UserRole


class LoginRequest(BaseModel):
    username: str
    password: str


class UserOut(ORMModel):
    user_id: uuid.UUID
    username: str
    email: str
    role: UserRole
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut

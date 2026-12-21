from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.auth.passwords import MAX_PASSWORD_LENGTH
from app.auth.users import MAX_EMAIL_LENGTH


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=1, max_length=MAX_EMAIL_LENGTH)
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


class AuthenticatedUserResponse(BaseModel):
    id: int
    email: str
    role: str


class SessionResponse(BaseModel):
    user: AuthenticatedUserResponse
    csrf_token: str
    expires_at: datetime
    idle_expires_at: datetime

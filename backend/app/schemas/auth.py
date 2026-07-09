from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.db.models.enums import UserRole

SELF_REGISTERABLE_ROLES = {UserRole.patient, UserRole.caregiver, UserRole.healthcare_professional}


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    name: str
    role: UserRole
    organization: str | None = None
    phone: str | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    user_id: UUID
    email: str
    name: str
    role: UserRole
    organization: str | None
    consent_status: str

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut

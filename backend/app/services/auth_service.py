from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.db.models.enums import ConsentStatus
from app.db.models.user import User
from app.schemas.auth import SELF_REGISTERABLE_ROLES, LoginRequest, RegisterRequest
from app.security import create_access_token, hash_password, verify_password


def register_user(db: Session, payload: RegisterRequest) -> User:
    if payload.role not in SELF_REGISTERABLE_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This role cannot self-register. Reviewer/admin accounts are provisioned by an administrator.",
        )
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        name=payload.name,
        role=payload.role,
        organization=payload.organization,
        phone=payload.phone,
        consent_status=ConsentStatus.not_requested,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, payload: LoginRequest) -> tuple[User, str]:
    user = db.query(User).filter(User.email == payload.email).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    token = create_access_token(user.user_id, user.role.value)
    return user, token

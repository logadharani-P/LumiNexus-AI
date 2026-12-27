"""Authentication, registration and profile endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.security import create_access_token, verify_password
from app.database.session import get_db
from app.models.models import (
    CitizenProfile,
    EmployeeProfile,
    MunicipalProfile,
    User,
    UserRole,
)
from app.schemas.schemas import LoginRequest, MeResponse, RegisterRequest, TokenResponse

router = APIRouter(prefix="/auth", tags=["authentication"])


def _profile_dict(user: User) -> dict:
    if user.role == UserRole.EMPLOYEE and user.employee_profile:
        profile = user.employee_profile
        return {
            "employee_code": profile.employee_code,
            "skills": profile.skills,
            "service_area": profile.service_area,
            "availability": profile.availability.value,
            "active_tasks": 0,
            "completed_tasks": profile.completed_tasks,
        }
    if user.role == UserRole.CITIZEN and user.citizen_profile:
        profile = user.citizen_profile
        return {
            "phone": profile.phone,
            "address": profile.address,
            "district": profile.district,
            "language": profile.language,
        }
    if user.role == UserRole.MUNICIPAL and user.municipal_profile:
        profile = user.municipal_profile
        return {"jurisdiction": profile.jurisdiction, "title": profile.title}
    return {}


def _token_response(user: User) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(user.id, user.role.value),
        user={
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role.value,
            "is_demo": bool(user.is_demo),
            "is_admin": bool(user.is_admin),
            "profile": _profile_dict(user),
        },
    )


def _unique_employee_code(db: Session) -> str:
    while True:
        code = f"EMP-{1000 + int(__import__('random').random() * 9000)}"
        if not db.query(EmployeeProfile).filter(EmployeeProfile.employee_code == code).first():
            return code


@router.post("/register", response_model=TokenResponse)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")

    user = User(
        email=payload.email.lower(),
        password_hash=_hash(payload.password),
        full_name=payload.full_name.strip(),
        role=UserRole(payload.role),
        is_demo=False,
    )
    db.add(user)
    db.flush()

    if user.role == UserRole.CITIZEN:
        db.add(
            CitizenProfile(
                user_id=user.id,
                phone=payload.phone,
                address=payload.address,
                district=payload.district,
                language=payload.language,
            )
        )
    elif user.role == UserRole.EMPLOYEE:
        db.add(
            EmployeeProfile(
                user_id=user.id,
                employee_code=payload.employee_code or _unique_employee_code(db),
                skills=payload.skills or ["electrical"],
                service_area=payload.service_area,
                latitude=payload.latitude,
                longitude=payload.longitude,
                availability="available",
            )
        )
    else:
        db.add(
            MunicipalProfile(
                user_id=user.id,
                jurisdiction=payload.jurisdiction,
                title=payload.title,
            )
        )
    db.commit()
    db.refresh(user)
    return _token_response(user)


def _hash(password: str) -> str:
    from app.core.security import hash_password

    return hash_password(password)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled.")
    return _token_response(user)


@router.get("/me", response_model=MeResponse)
def me(user: User = Depends(get_current_user)):
    return MeResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.value,
        is_demo=bool(user.is_demo),
        is_admin=bool(user.is_admin),
        profile=_profile_dict(user),
    )
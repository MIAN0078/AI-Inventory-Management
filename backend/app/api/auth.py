from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import CompanyContext, get_company_context, get_current_user, get_current_company, require_roles
from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models import Company, CompanyMembership, CompanyStatus, User, UserRole
from app.schemas import CompanyRead, LoginRequest, SessionResponse, UserCreate, UserRead

router = APIRouter(prefix="/auth", tags=["authentication"])


def issue_session_cookie(response: Response, user_id: int, company_id: int) -> None:
    response.set_cookie(
        key=settings.access_token_cookie_name,
        value=create_access_token(user_id, company_id),
        max_age=settings.access_token_expire_minutes * 60,
        httponly=True,
        secure=settings.secure_cookies,
        samesite="strict",
        path="/",
    )


def session_response(user: User, company: Company, membership: CompanyMembership) -> SessionResponse:
    user_read = UserRead.model_validate(user).model_copy(
        update={"role": membership.role, "company_id": company.id}
    )
    return SessionResponse(user=user_read, active_company=CompanyRead.model_validate(company))


@router.post("/setup", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
def setup_first_admin(
    payload: UserCreate,
    response: Response,
    db: Session = Depends(get_db),
):
    """Create and sign in the first administrator; disabled after initial setup."""
    # Serialize first-run setup attempts on PostgreSQL so only one initial admin wins.
    db.execute(text("SELECT pg_advisory_xact_lock(712041029)"))
    if db.scalar(select(func.count()).select_from(User)):
        db.rollback()
        raise HTTPException(status_code=409, detail="Initial setup has already been completed")
    user = User(
        email=payload.email.strip().lower(),
        password_hash=hash_password(payload.password),
        role=UserRole.ADMIN,
    )
    company = Company(name="Stockwise Workspace", status=CompanyStatus.ACTIVE, settings={})
    db.add(company)
    db.flush()
    db.add(user)
    db.flush()
    membership = CompanyMembership(company_id=company.id, user_id=user.id, role=UserRole.ADMIN)
    db.add(membership)
    db.commit()
    db.refresh(user)
    db.refresh(company)
    db.refresh(membership)
    issue_session_cookie(response, user.id, company.id)
    return session_response(user, company, membership)


@router.post("/login", response_model=SessionResponse)
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(func.lower(User.email) == str(payload.email).lower()))
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    membership = db.scalar(
        select(CompanyMembership)
        .join(Company, Company.id == CompanyMembership.company_id)
        .where(CompanyMembership.user_id == user.id, CompanyMembership.is_active.is_(True), Company.status == CompanyStatus.ACTIVE)
        .order_by(CompanyMembership.company_id)
        .limit(1)
    )
    if membership is None:
        raise HTTPException(status_code=403, detail="No active company membership is available")
    company = db.get(Company, membership.company_id)
    issue_session_cookie(response, user.id, company.id)
    return session_response(user, company, membership)


@router.post("/companies/{company_id}/select", response_model=SessionResponse)
def select_company(
    company_id: int,
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> SessionResponse:
    row = db.execute(
        select(CompanyMembership, Company)
        .join(Company, Company.id == CompanyMembership.company_id)
        .where(
            CompanyMembership.user_id == user.id,
            CompanyMembership.company_id == company_id,
            CompanyMembership.is_active.is_(True),
            Company.status == CompanyStatus.ACTIVE,
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(status_code=403, detail="Company access is not authorized")
    membership, company = row
    issue_session_cookie(response, user.id, company.id)
    return session_response(user, company, membership)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> Response:
    response.delete_cookie(
        key=settings.access_token_cookie_name,
        httponly=True,
        secure=settings.secure_cookies,
        samesite="strict",
        path="/",
    )
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserRead)
def get_me(context: CompanyContext = Depends(get_company_context)):
    return session_response(context.user, context.company, context.membership).user


@router.post("/users", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
    company: Company = Depends(get_current_company),
):
    user = User(
        email=str(payload.email).lower(),
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    try:
        db.flush()
        db.add(CompanyMembership(company_id=company.id, user_id=user.id, role=payload.role))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with that email already exists") from exc
    db.refresh(user)
    return user

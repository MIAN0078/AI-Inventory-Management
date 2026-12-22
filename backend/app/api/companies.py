from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import (
    CompanyContext,
    get_company_context,
    get_current_company,
    get_current_user,
    require_roles,
)
from app.db.session import get_db
from app.models import Company, CompanyMembership, CompanyStatus, User, UserRole
from app.schemas import (
    CompanyCreate,
    CompanyMemberCreate,
    CompanyMembershipRead,
    CompanyMembershipUpdate,
    CompanyListItem,
    CompanyRead,
    CompanyUpdate,
)

router = APIRouter(prefix="/companies", tags=["companies"])


def _membership_read(membership: CompanyMembership) -> CompanyMembershipRead:
    return CompanyMembershipRead(
        user_id=membership.user_id,
        email=membership.user.email,
        role=membership.role,
        is_active=membership.is_active,
        created_at=membership.created_at,
    )


@router.get("", response_model=list[CompanyListItem])
def list_companies(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[CompanyListItem]:
    rows = db.execute(
        select(Company, CompanyMembership.role)
        .join(CompanyMembership, CompanyMembership.company_id == Company.id)
        .where(CompanyMembership.user_id == user.id, CompanyMembership.is_active.is_(True))
        .order_by(Company.name, Company.id)
    ).all()
    return [
        CompanyListItem(**CompanyRead.model_validate(company).model_dump(), role=role)
        for company, role in rows
    ]


@router.get("/current", response_model=CompanyRead)
def current_company(context: CompanyContext = Depends(get_company_context)) -> CompanyRead:
    return CompanyRead.model_validate(context.company)


@router.post("", response_model=CompanyRead, status_code=status.HTTP_201_CREATED)
def create_company(
    payload: CompanyCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(UserRole.ADMIN)),
    _current_company: Company = Depends(get_current_company),
) -> CompanyRead:
    company = Company(name=payload.name, legal_name=payload.legal_name, status=CompanyStatus.ACTIVE, settings={})
    db.add(company)
    db.flush()
    db.add(CompanyMembership(company_id=company.id, user_id=user.id, role=UserRole.ADMIN, is_active=True))
    db.commit()
    db.refresh(company)
    return CompanyRead.model_validate(company)


@router.patch("/current", response_model=CompanyRead)
def update_current_company(
    payload: CompanyUpdate,
    db: Session = Depends(get_db),
    context: CompanyContext = Depends(get_company_context),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> CompanyRead:
    company = db.scalar(
        select(Company).where(Company.id == context.company.id).with_for_update()
    )
    if company is None:
        raise HTTPException(status_code=404, detail="Company not found")
    changes = payload.model_dump(exclude_unset=True)
    if "settings" in changes:
        company.settings = changes["settings"] or {}
    for field in ("name", "legal_name", "status"):
        if field in changes:
            setattr(company, field, changes[field])
    db.commit()
    db.refresh(company)
    return CompanyRead.model_validate(company)


@router.get("/current/members", response_model=list[CompanyMembershipRead])
def list_members(
    db: Session = Depends(get_db),
    context: CompanyContext = Depends(get_company_context),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> list[CompanyMembershipRead]:
    memberships = db.scalars(
        select(CompanyMembership)
        .where(CompanyMembership.company_id == context.company.id)
        .order_by(CompanyMembership.created_at, CompanyMembership.user_id)
    ).all()
    return [_membership_read(row) for row in memberships]


@router.post("/current/members", response_model=CompanyMembershipRead, status_code=status.HTTP_201_CREATED)
def add_member(
    payload: CompanyMemberCreate,
    db: Session = Depends(get_db),
    context: CompanyContext = Depends(get_company_context),
    _: User = Depends(require_roles(UserRole.ADMIN)),
    _current_company: Company = Depends(get_current_company),
) -> CompanyMembershipRead:
    db.scalar(select(Company).where(Company.id == context.company.id).with_for_update())
    user = db.scalar(select(User).where(func.lower(User.email) == payload.email))
    if user is None or not user.is_active:
        raise HTTPException(status_code=404, detail="An active user account with that email was not found")
    membership = CompanyMembership(
        company_id=context.company.id,
        user_id=user.id,
        role=payload.role,
        is_active=True,
    )
    db.add(membership)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="This user already has a company membership") from exc
    db.refresh(membership)
    return _membership_read(membership)


@router.patch("/current/members/{user_id}", response_model=CompanyMembershipRead)
def update_member(
    user_id: int,
    payload: CompanyMembershipUpdate,
    db: Session = Depends(get_db),
    context: CompanyContext = Depends(get_company_context),
    actor: User = Depends(require_roles(UserRole.ADMIN)),
) -> CompanyMembershipRead:
    db.scalar(select(Company).where(Company.id == context.company.id).with_for_update())
    membership = db.scalar(
        select(CompanyMembership)
        .where(CompanyMembership.company_id == context.company.id, CompanyMembership.user_id == user_id)
        .with_for_update()
    )
    if membership is None:
        raise HTTPException(status_code=404, detail="Company member not found")

    changes = payload.model_dump(exclude_unset=True)
    new_role = changes.get("role", membership.role)
    new_active = changes.get("is_active", membership.is_active)
    if membership.role == UserRole.ADMIN and membership.is_active and (
        new_role != UserRole.ADMIN or not new_active
    ):
        other_admins = db.scalar(
            select(func.count())
            .select_from(CompanyMembership)
            .where(
                CompanyMembership.company_id == context.company.id,
                CompanyMembership.role == UserRole.ADMIN,
                CompanyMembership.is_active.is_(True),
                CompanyMembership.user_id != user_id,
            )
        )
        if not other_admins:
            raise HTTPException(status_code=409, detail="A company must retain at least one active ADMIN")
    for field, value in changes.items():
        setattr(membership, field, value)
    db.commit()
    db.refresh(membership)
    return _membership_read(membership)

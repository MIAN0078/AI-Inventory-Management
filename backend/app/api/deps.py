
from collections.abc import Callable
from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models import Company, CompanyMembership, CompanyStatus, User, UserRole

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CompanyContext:
    company: Company
    membership: CompanyMembership
    user: User


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or missing access token",
        headers={"WWW-Authenticate": "Bearer"},
    )

    token = (
        credentials.credentials
        if credentials is not None
        else request.cookies.get(settings.access_token_cookie_name)
    )

    if token is None:
        raise unauthorized

    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )

        user_id = int(payload["sub"])
        company_id = payload.get("company_id")

        if company_id is not None:
            if isinstance(company_id, bool):
                raise ValueError("Invalid company context")

            company_id = int(company_id)

            if company_id < 1:
                raise ValueError("Invalid company context")

    except (jwt.PyJWTError, KeyError, TypeError, ValueError) as exc:
        raise unauthorized from exc

    user = db.get(User, user_id)

    if user is None or not user.is_active:
        raise unauthorized

    request.state.company_id = company_id

    return user


def get_company_context(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> CompanyContext:
    company_id = getattr(request.state, "company_id", None)

    query = (
        select(CompanyMembership, Company)
        .join(Company, Company.id == CompanyMembership.company_id)
        .where(
            CompanyMembership.user_id == user.id,
            CompanyMembership.is_active.is_(True),
        )
        .order_by(CompanyMembership.company_id)
    )

    if company_id is not None:
        row = db.execute(
            query.where(Company.id == company_id)
        ).one_or_none()

        if row is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Company access is not authorized",
            )

        membership, company = row

    else:
        memberships = db.execute(query).all()

        if not memberships:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No active company membership is available",
            )

        if len(memberships) > 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Select an active company before continuing",
            )

        membership, company = memberships[0]

    if company.status != CompanyStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This company is suspended",
        )

    return CompanyContext(
        company=company,
        membership=membership,
        user=user,
    )


def get_current_company(
    context: CompanyContext = Depends(get_company_context),
) -> Company:
    return context.company


def require_roles(*roles: UserRole) -> Callable:
    def role_dependency(
        context: CompanyContext = Depends(get_company_context),
    ) -> User:
        if context.membership.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient role",
            )

        return context.user

    return role_dependency

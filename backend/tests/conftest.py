import os
import secrets

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

os.environ.update(
    {
        "DATABASE_URL": "postgresql+psycopg://test:test@localhost/test_inventory",
        "REDIS_URL": "redis://localhost:6379/0",
        "JWT_SECRET_KEY": secrets.token_urlsafe(48),
        "JWT_ALGORITHM": "HS256",
        "ACCESS_TOKEN_EXPIRE_MINUTES": "30",
        "SECURE_COOKIES": "false",
        "FRONTEND_ORIGIN": "http://localhost:3000",
    }
)

from app.db.session import Base  # noqa: E402
from app import models  # noqa: E402, F401 - load all mapped tables
from app.models import Company, CompanyMembership, CompanyStatus, User, UserRole  # noqa: E402


@pytest.fixture
def db_session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    Base.metadata.drop_all(engine)
    engine.dispose()




@pytest.fixture
def company(db_session):
    row = Company(name="Test Workspace", status=CompanyStatus.ACTIVE, settings={})
    db_session.add(row)
    db_session.commit()
    db_session.refresh(row)
    return row


@pytest.fixture
def admin(db_session, company):
    user = User(email="admin@example.com", password_hash="not-used-in-this-test", role=UserRole.ADMIN)
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    db_session.add(CompanyMembership(company_id=company.id, user_id=user.id, role=UserRole.ADMIN))
    db_session.commit()
    return user

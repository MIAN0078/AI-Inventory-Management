import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.deps import CompanyContext, get_company_context
from app.db.session import Base, get_db
from app.main import app
from app.models import Company, CompanyMembership, CompanyStatus, User, UserRole


@pytest.fixture
def supplier_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)

    with Session(engine, expire_on_commit=False) as db:
        company = Company(
            name="Supplier Test Workspace",
            status=CompanyStatus.ACTIVE,
            settings={},
        )
        user = User(
            email="supplier-admin@example.com",
            password_hash="test-only",
            role=UserRole.ADMIN,
        )
        db.add_all((company, user))
        db.flush()
        membership = CompanyMembership(
            company_id=company.id,
            user_id=user.id,
            role=UserRole.ADMIN,
        )
        db.add(membership)
        db.commit()
        context = CompanyContext(company, membership, user)

    def override_get_db():
        with Session(engine) as db:
            yield db

    original_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_company_context] = lambda: context

    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_create_supplier_returns_created_supplier_in_list(supplier_client):
    response = supplier_client.post(
        "/suppliers",
        json={"name": "Acme Supply", "email": "orders@acme.example"},
    )

    assert response.status_code == 201
    created = response.json()
    assert created["name"] == "Acme Supply"
    assert created["email"] == "orders@acme.example"
    assert created["contact_person"] is None
    assert created["phone"] is None
    assert created["address"] is None
    assert created["notes"] is None

    listed = supplier_client.get("/suppliers")
    assert listed.status_code == 200
    assert [supplier["id"] for supplier in listed.json()] == [created["id"]]


def test_supplier_validation_and_duplicate_handling(supplier_client):
    invalid_email = supplier_client.post(
        "/suppliers",
        json={"name": "Invalid Email Supplier", "email": "not-an-email"},
    )
    assert invalid_email.status_code == 422

    supplier_client.post(
        "/suppliers",
        json={"name": "Acme Supply", "email": "shared@example.com"},
    )
    duplicate_name = supplier_client.post(
        "/suppliers",
        json={"name": "Acme Supply", "email": "another@example.com"},
    )
    assert duplicate_name.status_code == 409

    duplicate_email = supplier_client.post(
        "/suppliers",
        json={"name": "Acme Services", "email": "shared@example.com"},
    )
    assert duplicate_email.status_code == 201


def test_update_and_deactivate_supplier(supplier_client):
    created = supplier_client.post(
        "/suppliers",
        json={"name": "Acme Supply"},
    )
    supplier_id = created.json()["id"]

    updated = supplier_client.patch(
        f"/suppliers/{supplier_id}",
        json={"phone": "+1-555-0100"},
    )
    assert updated.status_code == 200
    assert updated.json()["phone"] == "+1-555-0100"

    deactivated = supplier_client.delete(f"/suppliers/{supplier_id}")
    assert deactivated.status_code == 200
    assert deactivated.json()["is_active"] is False
    assert supplier_client.get("/suppliers").json() == []
    assert len(supplier_client.get("/suppliers?include_inactive=true").json()) == 1

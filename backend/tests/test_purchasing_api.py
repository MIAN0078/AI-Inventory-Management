from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.deps import CompanyContext, get_company_context
from app.db.session import Base, get_db
from app.main import app
from app.models import (
    Company,
    CompanyMembership,
    CompanyStatus,
    Product,
    Supplier,
    User,
    UserRole,
)


@pytest.fixture
def purchasing_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)

    with Session(engine, expire_on_commit=False) as db:
        company = Company(
            name="Purchasing Test Workspace",
            status=CompanyStatus.ACTIVE,
            settings={},
        )
        user = User(
            email="purchasing-admin@example.com",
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
        supplier = Supplier(company_id=company.id, name="Test Supplier")
        product = Product(
            company_id=company.id,
            sku="PO-TEST-001",
            name="Purchase Order Test Product",
            unit_price=Decimal("10.00"),
            cost_price=Decimal("4.50"),
            quantity_on_hand=0,
            reorder_level=0,
        )
        db.add_all((membership, supplier, product))
        db.commit()
        context = CompanyContext(company, membership, user)
        supplier_id = supplier.id
        product_id = product.id

    def override_get_db():
        with Session(engine) as db:
            yield db

    original_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_company_context] = lambda: context

    try:
        with TestClient(app) as client:
            yield client, supplier_id, product_id
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_purchase_order_creation_listing_status_and_receiving(purchasing_client):
    client, supplier_id, product_id = purchasing_client
    created = client.post(
        "/purchase-orders",
        json={
            "supplier_id": supplier_id,
            "order_number": "PO-TEST-001",
            "order_date": "2026-12-23",
            "items": [
                {
                    "product_id": product_id,
                    "ordered_quantity": 5,
                    "unit_cost": "4.50",
                }
            ],
        },
    )

    assert created.status_code == 201
    order = created.json()
    assert order["total_amount"] == "22.50"

    listed = client.get("/purchase-orders")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [order["id"]]

    ordered = client.patch(
        f"/purchase-orders/{order['id']}/status",
        json={"status": "ORDERED"},
    )
    assert ordered.status_code == 200
    assert ordered.json()["status"] == "ORDERED"

    received = client.post(
        f"/purchase-orders/{order['id']}/items/{order['items'][0]['id']}/receive",
        json={"quantity_received": 2},
    )
    assert received.status_code == 200
    assert received.json()["status"] == "PARTIALLY_RECEIVED"
    assert received.json()["items"][0]["received_quantity"] == 2

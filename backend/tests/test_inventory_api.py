
from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.api.products import (
    adjust_stock,
    create_product,
    delete_product,
    get_product,
    list_products,
    list_stock_adjustments,
    update_product,
)
from app.api.deps import require_roles
from app.models import Company, CompanyStatus, Product, User, UserRole
from app.schemas import ProductCreate, ProductUpdate, StockAdjustmentCreate
from app.main import app


def test_product_crud_and_stock_adjustments(db_session, admin, company):
    product = create_product(
        ProductCreate(
            sku=" SKU-01 ",
            name=" Desk lamp ",
            category=" Lighting ",
            unit_price=Decimal("24.50"),
            cost_price=Decimal("12.25"),
            supplier_name=" Acme Supply ",
            initial_stock=8,
            reorder_level=3,
        ),
        db_session,
        admin,
        company,
    )
    assert product.sku == "SKU-01"
    assert product.name == "Desk lamp"
    assert product.quantity_on_hand == 8
    assert product.unit_price == Decimal("24.50")
    assert product.cost_price == Decimal("12.25")
    assert product.supplier_name == "Acme Supply"

    with pytest.raises(HTTPException) as duplicate_error:
        create_product(
            ProductCreate(sku="SKU-01", name="Duplicate SKU", unit_price=Decimal("1.00")),
            db_session,
            admin,
            company,
        )
    assert duplicate_error.value.status_code == 409

    adjustment = adjust_stock(
        product.id,
        StockAdjustmentCreate(delta=-2, reason="Cycle count"),
        db_session,
        admin,
        company,
    )
    assert adjustment.delta == -2
    assert adjustment.quantity_after == 6

    history = list_stock_adjustments(
        product.id,
        skip=0,
        limit=50,
        db=db_session,
        _=admin,
        company=company,
    )
    assert history[0].user_email == admin.email
    assert history[0].reason == "Cycle count"

    listed = list_products(
        search="lamp",
        skip=0,
        limit=100,
        db=db_session,
        _=admin,
        company=company,
    )
    assert [item.id for item in listed] == [product.id]

    updated = update_product(
        product.id,
        ProductUpdate(
            name="Reading lamp",
            unit_price=Decimal("25.75"),
            cost_price=Decimal("13.10"),
        ),
        db_session,
        admin,
        company,
    )
    assert updated.name == "Reading lamp"
    assert updated.unit_price == Decimal("25.75")
    assert updated.cost_price == Decimal("13.10")

    delete_product(product.id, db_session, admin, company)
    assert list_products(
        search=None,
        skip=0,
        limit=100,
        db=db_session,
        _=admin,
        company=company,
    ) == []


def test_stock_cannot_become_negative(db_session, admin, company):
    product = create_product(
        ProductCreate(
            sku="SKU-02",
            name="Notebook",
            unit_price=Decimal("3.25"),
            initial_stock=1,
        ),
        db_session,
        admin,
        company,
    )

    with pytest.raises(HTTPException) as error:
        adjust_stock(
            product.id,
            StockAdjustmentCreate(delta=-2, reason="Damaged"),
            db_session,
            admin,
            company,
        )

    assert error.value.status_code == 422
    assert db_session.get(Product, product.id).quantity_on_hand == 1


def test_staff_cannot_use_admin_role_dependency(admin, company):
    from app.api.deps import CompanyContext
    from app.models import CompanyMembership

    staff = User(
        email="staff@example.com",
        password_hash="unused",
        role=UserRole.STAFF,
    )
    staff_membership = CompanyMembership(
        company_id=company.id,
        user_id=staff.id,
        role=UserRole.STAFF,
    )

    with pytest.raises(HTTPException) as error:
        require_roles(UserRole.ADMIN)(
            CompanyContext(company, staff_membership, staff)
        )

    assert error.value.status_code == 403
    assert admin.role == UserRole.ADMIN


def test_other_company_cannot_access_product(
    db_session,
    admin,
    company,
):
    other_company = Company(
        name="Another Workspace",
        status=CompanyStatus.ACTIVE,
        settings={},
    )
    db_session.add(other_company)
    db_session.commit()
    db_session.refresh(other_company)

    product = create_product(
        ProductCreate(
            sku="PRIVATE-001",
            name="Private Company Product",
            unit_price=Decimal("100.00"),
            initial_stock=5,
        ),
        db_session,
        admin,
        company,
    )

    # Company B must not see Company A's products.
    other_products = list_products(
        search=None,
        skip=0,
        limit=100,
        db=db_session,
        _=admin,
        company=other_company,
    )
    assert other_products == []

    # Company B must not read Company A's individual product.
    with pytest.raises(HTTPException) as get_error:
        get_product(
            product.id,
            db_session,
            admin,
            other_company,
        )
    assert get_error.value.status_code == 404

    # Company B must not read Company A's stock history.
    with pytest.raises(HTTPException) as history_error:
        list_stock_adjustments(
            product.id,
            skip=0,
            limit=50,
            db=db_session,
            _=admin,
            company=other_company,
        )
    assert history_error.value.status_code == 404

    # Company B must not change Company A's product.
    with pytest.raises(HTTPException) as update_error:
        update_product(
            product.id,
            ProductUpdate(name="Unauthorized Change"),
            db_session,
            admin,
            other_company,
        )
    assert update_error.value.status_code == 404

    # Company B must not adjust Company A's stock.
    with pytest.raises(HTTPException) as stock_error:
        adjust_stock(
            product.id,
            StockAdjustmentCreate(delta=10, reason="Unauthorized"),
            db_session,
            admin,
            other_company,
        )
    assert stock_error.value.status_code == 404

    # Company B must not delete Company A's product.
    with pytest.raises(HTTPException) as delete_error:
        delete_product(
            product.id,
            db_session,
            admin,
            other_company,
        )
    assert delete_error.value.status_code == 404

    # Verify original company data remains unchanged.
    db_session.refresh(product)
    assert product.name == "Private Company Product"
    assert product.quantity_on_hand == 5
    assert product.is_active is True
    assert product.company_id == company.id


def test_stock_adjustment_rejects_zero_and_blank_reason():
    with pytest.raises(ValueError):
        StockAdjustmentCreate(delta=0, reason="count")

    with pytest.raises(ValueError):
        StockAdjustmentCreate(delta=1, reason="  ")


def test_product_and_auth_routes_are_registered():
    routes = {
        (path, method.upper())
        for path, operations in app.openapi()["paths"].items()
        for method in operations
    }

    assert ("/products", "GET") in routes
    assert ("/products", "POST") in routes
    assert ("/products/{product_id}", "GET") in routes
    assert ("/products/{product_id}", "PATCH") in routes
    assert ("/products/{product_id}", "DELETE") in routes
    assert ("/products/{product_id}/adjustments", "POST") in routes
    assert ("/products/{product_id}/adjustments", "GET") in routes
    assert ("/auth/login", "POST") in routes
    assert ("/auth/setup", "POST") in routes
    assert ("/auth/logout", "POST") in routes
    assert ("/dashboard/summary", "GET") in routes

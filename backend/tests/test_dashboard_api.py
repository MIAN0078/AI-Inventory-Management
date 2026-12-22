from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.api.dashboard import get_inventory_summary
from app.api.products import create_product
from app.schemas import ProductCreate


def test_summary_calculates_active_stock_and_excludes_archived_products(db_session, admin, company):
    create_product(
        ProductCreate(sku="HEALTHY", name="Healthy item", unit_price=Decimal("10.00"), initial_stock=10, reorder_level=2),
        db_session,
        admin,
        company,
    )
    create_product(
        ProductCreate(sku="LOW", name="Low item", unit_price=Decimal("4.00"), initial_stock=2, reorder_level=3),
        db_session,
        admin,
        company,
    )
    create_product(
        ProductCreate(sku="OUT", name="Out item", unit_price=Decimal("2.00"), initial_stock=0, reorder_level=5),
        db_session,
        admin,
        company,
    )
    archived = create_product(
        ProductCreate(sku="OLD", name="Archived item", unit_price=Decimal("500.00"), initial_stock=10),
        db_session,
        admin,
        company,
    )
    archived.is_active = False
    db_session.commit()

    summary = get_inventory_summary(db_session, admin, company)

    assert summary.total_products == 3
    assert summary.total_units == 12
    assert summary.inventory_value == Decimal("108.00")
    assert summary.average_unit_value == Decimal("9.00")
    assert summary.stock_received_30d == 12
    assert summary.stock_removed_30d == 0
    assert summary.movements_30d == 2
    assert summary.healthy_products == 1
    assert summary.low_stock_products == 1
    assert summary.out_of_stock_products == 1
    assert [product.sku for product in summary.top_products] == ["HEALTHY", "LOW", "OUT"]
    assert {product.sku for product in summary.replenishment} == {"LOW", "OUT"}
    assert all(movement.user_email == admin.email for movement in summary.recent_movements)
    assert all(movement.sku != "OLD" for movement in summary.recent_movements)


def test_inventory_value_uses_decimal_unit_price_and_quantity(db_session, admin, company):
    item = create_product(
        ProductCreate(
            sku="DECIMAL",
            name="Decimal pricing",
            unit_price=Decimal("150.05"),
            cost_price=Decimal("97.25"),
            initial_stock=10,
        ),
        db_session,
        admin,
        company,
    )
    summary = get_inventory_summary(db_session, admin, company)

    assert item.unit_price == Decimal("150.05")
    assert item.cost_price == Decimal("97.25")
    assert summary.inventory_value == Decimal("1500.50")
    assert summary.average_unit_value == Decimal("150.05")
    assert summary.total_units == 10
    assert summary.inventory_value / summary.total_units == Decimal("150.05")


def test_empty_catalog_summary_has_zero_metrics(db_session, admin, company):
    summary = get_inventory_summary(db_session, admin, company)

    assert summary.total_products == 0
    assert summary.total_units == 0
    assert summary.inventory_value == Decimal("0.00")
    assert summary.average_unit_value == Decimal("0.00")
    assert summary.top_products == []
    assert summary.replenishment == []
    assert summary.recent_movements == []
    assert summary.inventory_trend_30d == []


def test_inventory_trend_reconstructs_stock_from_real_adjustment_deltas(db_session, admin, company):
    product = create_product(
        ProductCreate(sku="TREND", name="Trend item", unit_price=Decimal("12.50"), initial_stock=10),
        db_session,
        admin,
        company,
    )
    today = datetime.now(UTC).date()
    created_at = datetime.combine(today - timedelta(days=10), datetime.min.time(), tzinfo=UTC)
    product.created_at = created_at
    product.adjustments[0].created_at = created_at
    product.quantity_on_hand = 15
    db_session.add(
        type(product.adjustments[0])(
            product_id=product.id,
            user_id=admin.id,
            company_id=company.id,
            delta=5,
            quantity_after=15,
            reason="Trend test receipt",
            created_at=datetime.combine(today - timedelta(days=2), datetime.min.time(), tzinfo=UTC),
        )
    )
    db_session.commit()
    assert product.created_at.date() == today - timedelta(days=10)

    summary = get_inventory_summary(db_session, admin, company)

    assert len(summary.inventory_trend_30d) == 30
    before_receipt = next(point for point in summary.inventory_trend_30d if point.date == (today - timedelta(days=3)).isoformat())
    after_receipt = next(point for point in summary.inventory_trend_30d if point.date == (today - timedelta(days=1)).isoformat())
    assert before_receipt.total_units == 10
    assert before_receipt.inventory_value == Decimal("125.00")
    assert after_receipt.total_units == 15
    assert after_receipt.inventory_value == Decimal("187.50")

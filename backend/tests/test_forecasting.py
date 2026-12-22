from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from math import ceil

import pytest
from fastapi import HTTPException
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.api.deps import get_current_user
from app.api.forecasting import get_forecast_summary, get_product_forecast, record_demand_observations
from app.models import Company, DemandObservation, Product, User, UserRole
from app.schemas import DemandObservationBatch, ProductCreate
from app.api.products import create_product
from app.main import app
from app.services.demand_forecasting import _features, forecast_product


def _product(db_session, admin, company, sku="FORECAST-01"):
    return create_product(
        ProductCreate(sku=sku, name=f"Product {sku}", unit_price=Decimal("8.00"), initial_stock=40, reorder_level=8),
        db_session,
        admin,
        company,
    )


def _add_history(db_session, product, admin, days=42):
    today = datetime.now(UTC).date()
    start = today - timedelta(days=days)
    rows = []
    for offset in range(days):
        demand_day = start + timedelta(days=offset)
        # Test-only observations exercise a weekly pattern and gradual trend.
        units = 5 + (3 if demand_day.weekday() == 0 else 0) + offset // 14
        rows.append(
            DemandObservation(
    product_id=product.id,
    company_id=product.company_id,
                demand_date=demand_day,
                units=units,
                source="isolated test fixture",
                recorded_by=admin.id,
            )
        )
    db_session.add_all(rows)
    db_session.commit()
    return rows


def test_forecast_is_unavailable_without_explicit_demand_history(db_session, admin, company):
    product = _product(db_session, admin, company)
    summary = get_forecast_summary(horizon_days=7, db=db_session, _=admin, company=company)

    assert summary.model_status == "awaiting_demand_data"
    assert summary.forecastable_products == 0
    assert summary.products[0].forecast_status == "unavailable"
    assert "verified daily demand" in summary.products[0].unavailable_reason
    assert summary.products[0].predicted_demand_units is None


def test_forecast_returns_weekly_trend_prediction_and_holdout_metrics(db_session, admin, company):
    product = _product(db_session, admin, company)
    history = _add_history(db_session, product, admin)

    result, actual_series, forecast_series = forecast_product(product, history, 15)

    assert result["forecast_status"] == "available"
    assert result["history_days"] == 42
    assert result["evaluation_holdout_days"] == 7
    assert result["evaluation_mae_units"] is not None
    assert result["predicted_demand_units"] >= 0
    assert result["estimated_stock_after_horizon"] >= 0
    assert result["stockout_risk"] in {"low", "watch", "high"}
    assert result["suggested_reorder_units"] == max(
        0,
        ceil(result["predicted_demand_units"] + product.reorder_level - product.quantity_on_hand),
    )
    assert len(actual_series) == 30
    assert len(forecast_series) == 15


def test_evaluation_fits_only_before_chronological_holdout(db_session, admin, company):
    product = _product(db_session, admin, company)
    history = _add_history(db_session, product, admin)
    result, _, _ = forecast_product(product, history, 7)
    values = sorted(history, key=lambda row: row.demand_date)
    anchor = values[0].demand_date
    split = len(values) - 7
    expected_model = make_pipeline(StandardScaler(), Ridge(alpha=2.0))
    expected_model.fit(_features([row.demand_date for row in values[:split]], anchor), [row.units for row in values[:split]])
    expected_predictions = expected_model.predict(_features([row.demand_date for row in values[split:]], anchor))
    expected_mae = mean_absolute_error([row.units for row in values[split:]], expected_predictions)

    assert result["evaluation_mae_units"] == pytest.approx(expected_mae)


def test_stale_or_gapped_history_is_not_forecast(db_session, admin, company):
    product = _product(db_session, admin, company)
    today = datetime.now(UTC).date()
    recent_but_gapped = [
        DemandObservation(product_id=product.id, demand_date=today - timedelta(days=offset), units=5, source="test")
        for offset in (1, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34)
    ]
    result, _, _ = forecast_product(product, recent_but_gapped, 7, today)

    assert result["forecast_status"] == "unavailable"
    assert result["history_days"] < 28


def test_demand_batch_validates_completed_dates_and_duplicate_sku_days():
    yesterday = date.today() - timedelta(days=1)
    with pytest.raises(ValueError):
        DemandObservationBatch(observations=[{"sku": "X", "demand_date": date.today(), "units": 1, "source": "POS"}])
    with pytest.raises(ValueError):
        DemandObservationBatch(observations=[
            {"sku": "X", "demand_date": yesterday, "units": 1, "source": "POS"},
            {"sku": "x", "demand_date": yesterday, "units": 2, "source": "POS"},
        ])
    with pytest.raises(ValueError):
        DemandObservationBatch(observations=[{"sku": "X", "demand_date": yesterday, "units": -1, "source": "POS"}])


def test_forecasting_endpoint_handlers_import_actual_demand_and_refuse_duplicates(db_session, admin, company):
    product = _product(db_session, admin, company)
    today = datetime.now(UTC).date()
    payload = DemandObservationBatch(observations=[
        {
            "sku": product.sku,
            "demand_date": today - timedelta(days=42 - offset),
            "units": 6 + offset // 14,
            "source": "Verified sales export",
        }
        for offset in range(42)
    ])

    with pytest.raises(HTTPException) as unknown_sku:
        record_demand_observations(
            DemandObservationBatch(observations=[
                {"sku": "UNKNOWN-SKU", "demand_date": today - timedelta(days=1), "units": 2, "source": "Verified export"}
            ]),
            db_session,
            admin,
            company,
        )
    assert unknown_sku.value.status_code == 404
    imported = record_demand_observations(payload, db_session, admin, company)
    summary = get_forecast_summary(horizon_days=15, db=db_session, _=admin, company=company)
    detail = get_product_forecast(product.id, horizon_days=15, db=db_session, _=admin, company=company)

    assert imported.imported_count == 42
    assert summary.horizon_days == 15
    assert summary.demand_observation_count == 42
    assert summary.forecastable_products == 1
    assert summary.products[0].forecast_status == "available"
    assert len(detail.daily_forecast) == 15
    with pytest.raises(HTTPException) as duplicate:
        record_demand_observations(DemandObservationBatch(observations=[payload.observations[0]]), db_session, admin, company)
    assert duplicate.value.status_code == 409


def test_forecasting_routes_are_registered_and_require_current_user_dependency():
    from app.api.forecasting import router

    routes = {route.path: route for route in router.routes}
    assert routes["/forecasting/summary"].methods == {"GET"}
    assert routes["/forecasting/products/{product_id}"].methods == {"GET"}
    assert routes["/forecasting/demand"].methods == {"POST"}
    assert any(dependency.call is get_current_user for route in routes.values() for dependency in route.dependant.dependencies)
    assert "/forecasting/summary" in app.openapi()["paths"]






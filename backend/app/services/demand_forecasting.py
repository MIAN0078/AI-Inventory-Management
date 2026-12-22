from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from math import ceil, cos, pi, sin
from typing import Iterable

from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.models import DemandObservation, Product

MODEL_NAME = "Weekly trend regression"
MODEL_VERSION = "ridge-weekday-trend-v1"
MINIMUM_HISTORY_DAYS = 28
EVALUATION_HOLDOUT_DAYS = 7
MAX_HISTORY_DAYS = 180
MAX_RECORD_AGE_DAYS = 7
EVALUATION_METHOD = (
    "Chronological holdout: the latest 7 consecutive recorded days are evaluated; "
    "the final model is then refit using all available consecutive history."
)


def _features(dates: list[date], anchor: date) -> list[list[float]]:
    rows = []
    for value in dates:
        day_index = (value - anchor).days
        weekly_angle = 2 * pi * value.weekday() / 7
        rows.append([day_index / 30.0, sin(weekly_angle), cos(weekly_angle)])
    return rows


def _consecutive_tail(observations: Iterable[DemandObservation], today: date) -> list[DemandObservation]:
    ordered = sorted(observations, key=lambda row: row.demand_date)
    if not ordered or (today - ordered[-1].demand_date).days > MAX_RECORD_AGE_DAYS:
        return []

    tail = [ordered[-1]]
    for row in reversed(ordered[:-1]):
        if row.demand_date != tail[-1].demand_date - timedelta(days=1):
            break
        tail.append(row)
        if len(tail) == MAX_HISTORY_DAYS:
            break
    return list(reversed(tail))


def unavailable_reason(
    observations: list[DemandObservation],
    today: date,
    total_count: int | None = None,
    latest_date: date | None = None,
) -> tuple[int, str]:
    count = total_count if total_count is not None else len(observations)
    last_date = latest_date or max((row.demand_date for row in observations), default=None)
    if count == 0:
        return 0, "No verified daily demand observations have been recorded for this product."
    if last_date and (today - last_date).days > MAX_RECORD_AGE_DAYS:
        return 0, "The latest demand observation is more than 7 days old."
    history = _consecutive_tail(observations, today)
    if len(history) < MINIMUM_HISTORY_DAYS:
        return len(history), f"At least {MINIMUM_HISTORY_DAYS} consecutive completed days are required."
    return len(history), "Demand history is not sufficient for the selected model."


def forecast_product(
    product: Product,
    observations: list[DemandObservation],
    horizon_days: int,
    today: date | None = None,
    total_observation_count: int | None = None,
    latest_observation_date: date | None = None,
) -> tuple[dict, list[dict], list[dict]]:
    """Fit a per-product weekly trend model and return forecast and chart series."""
    current_day = today or datetime.now(UTC).date()
    history = _consecutive_tail(observations, current_day)
    latest_date = latest_observation_date or max((row.demand_date for row in observations), default=None)
    base = {
        "product_id": product.id,
        "sku": product.sku,
        "name": product.name,
        "current_stock_units": product.quantity_on_hand,
        "reorder_level": product.reorder_level,
        "horizon_days": horizon_days,
        "latest_demand_date": latest_date,
    }

    if len(history) < MINIMUM_HISTORY_DAYS:
        history_days, reason = unavailable_reason(
            observations, current_day, total_observation_count, latest_date
        )
        return (
            {
                **base,
                "forecast_status": "unavailable",
                "unavailable_reason": reason,
                "history_days": history_days,
                "predicted_demand_units": None,
                "estimated_stock_after_horizon": None,
                "uncovered_demand_units": None,
                "stockout_risk": None,
                "suggested_reorder_units": None,
                "evaluation_holdout_days": None,
                "evaluation_mae_units": None,
                "evaluation_wape_percent": None,
            },
            [],
            [],
        )

    history_dates = [row.demand_date for row in history]
    actual = [float(row.units) for row in history]
    anchor = history_dates[0]
    holdout = EVALUATION_HOLDOUT_DAYS

    # The scaler and regressor are fit only on the earlier observations. The
    # last 7 contiguous days are held out chronologically to avoid leakage.
    evaluation_model = make_pipeline(StandardScaler(), Ridge(alpha=2.0))
    evaluation_model.fit(_features(history_dates[:-holdout], anchor), actual[:-holdout])
    held_out_prediction = evaluation_model.predict(_features(history_dates[-holdout:], anchor))
    mae = float(mean_absolute_error(actual[-holdout:], held_out_prediction))
    actual_total = sum(actual[-holdout:])
    wape = (
        float(sum(abs(actual_value - float(predicted)) for actual_value, predicted in zip(actual[-holdout:], held_out_prediction, strict=True)) / actual_total * 100)
        if actual_total > 0
        else None
    )

    model = make_pipeline(StandardScaler(), Ridge(alpha=2.0))
    model.fit(_features(history_dates, anchor), actual)
    forecast_dates = [current_day + timedelta(days=offset) for offset in range(1, horizon_days + 1)]
    raw_forecast = model.predict(_features(forecast_dates, anchor))
    daily_forecast = [max(0.0, float(value)) for value in raw_forecast]
    demand_total = sum(daily_forecast)
    estimated_remaining = max(0.0, product.quantity_on_hand - demand_total)
    uncovered = max(0.0, demand_total - product.quantity_on_hand)
    risk = "high" if uncovered > 0 else "watch" if estimated_remaining <= product.reorder_level else "low"
    suggested_reorder = max(0, ceil(demand_total + product.reorder_level - product.quantity_on_hand))

    result = {
        **base,
        "forecast_status": "available",
        "unavailable_reason": None,
        "history_days": len(history),
        "predicted_demand_units": demand_total,
        "estimated_stock_after_horizon": estimated_remaining,
        "uncovered_demand_units": uncovered,
        "stockout_risk": risk,
        "suggested_reorder_units": suggested_reorder,
        "evaluation_holdout_days": holdout,
        "evaluation_mae_units": mae,
        "evaluation_wape_percent": wape,
    }
    history_series = [
        {"date": row.demand_date, "actual_units": row.units, "predicted_units": None}
        for row in history[-30:]
    ]
    forecast_series = [
        {"date": day, "actual_units": None, "predicted_units": demand}
        for day, demand in zip(forecast_dates, daily_forecast, strict=True)
    ]
    return result, history_series, forecast_series


def forecast_batch(
    products: list[Product],
    observations: list[DemandObservation],
    horizon_days: int,
    today: date | None = None,
    observation_stats: dict[int, tuple[int, date | None]] | None = None,
) -> list[dict]:
    by_product: dict[int, list[DemandObservation]] = {}
    for row in observations:
        by_product.setdefault(row.product_id, []).append(row)
    return [
        forecast_product(
            product,
            by_product.get(product.id, []),
            horizon_days,
            today,
            *(observation_stats.get(product.id, (0, None)) if observation_stats else (None, None)),
        )[0]
        for product in products
    ]

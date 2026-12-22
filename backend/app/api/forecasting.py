from datetime import UTC, date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_company, get_current_user
from app.db.session import get_db
from app.models import Company, DemandObservation, Product, User
from app.schemas import (
    DemandImportResult,
    DemandObservationBatch,
    ForecastSummary,
    ProductForecastDetail,
)
from app.services.demand_forecasting import (
    EVALUATION_METHOD,
    MAX_HISTORY_DAYS,
    MODEL_NAME,
    MODEL_VERSION,
    forecast_batch,
    forecast_product,
)

router = APIRouter(prefix="/forecasting", tags=["demand forecasting"])


def _recent_observations(db: Session, product_ids: list[int], today: date) -> list[DemandObservation]:
    if not product_ids:
        return []
    cutoff = today - timedelta(days=MAX_HISTORY_DAYS + 7)
    ranked = (
        select(
            DemandObservation.id.label("observation_id"),
            func.row_number()
            .over(
                partition_by=DemandObservation.product_id,
                order_by=DemandObservation.demand_date.desc(),
            )
            .label("history_rank"),
        )
        .where(
            DemandObservation.product_id.in_(product_ids),
            DemandObservation.demand_date >= cutoff,
            DemandObservation.demand_date < today,
        )
        .subquery()
    )
    return list(
        db.scalars(
            select(DemandObservation)
            .join(ranked, ranked.c.observation_id == DemandObservation.id)
            .where(ranked.c.history_rank <= MAX_HISTORY_DAYS + 7)
            .order_by(DemandObservation.product_id, DemandObservation.demand_date)
        )
    )


def _observation_stats(db: Session, product_ids: list[int]) -> dict[int, tuple[int, date | None]]:
    if not product_ids:
        return {}
    rows = db.execute(
        select(
            DemandObservation.product_id,
            func.count(DemandObservation.id),
            func.max(DemandObservation.demand_date),
        )
        .where(DemandObservation.product_id.in_(product_ids))
        .group_by(DemandObservation.product_id)
    ).all()
    return {product_id: (int(count), latest) for product_id, count, latest in rows}


@router.get("/summary", response_model=ForecastSummary)
def get_forecast_summary(
    horizon_days: Literal[7, 15, 30] = Query(default=7),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
    company: Company = Depends(get_current_company),
) -> ForecastSummary:
    """Forecast per product using verified daily demand; stock adjustments are excluded.

    This synchronous FastAPI handler runs in Starlette's worker pool, keeping
    per-product sklearn fitting off the event loop used by normal API requests.
    """
    today = datetime.now(UTC).date()
    products = list(
        db.scalars(
            select(Product)
            .where(Product.company_id == company.id, Product.is_active.is_(True))
            .order_by(Product.name, Product.id)
        )
    )
    product_ids = [product.id for product in products]
    recent = _recent_observations(db, product_ids, today)
    stats = _observation_stats(db, product_ids)
    results = forecast_batch(products, recent, horizon_days, today, stats)
    available = [row for row in results if row["forecast_status"] == "available"]
    observation_count = sum(count for count, _ in stats.values())
    latest_date = max((latest for _, latest in stats.values() if latest), default=None)

    return ForecastSummary(
        model_name=MODEL_NAME,
        model_version=MODEL_VERSION,
        model_status="ready" if available else "awaiting_demand_data",
        horizon_days=horizon_days,
        total_active_products=len(products),
        forecastable_products=len(available),
        unavailable_products=len(results) - len(available),
        demand_observation_count=observation_count,
        latest_demand_date=latest_date,
        predicted_demand_units=(sum(row["predicted_demand_units"] for row in available) if available else None),
        high_stockout_risk_products=(sum(row["stockout_risk"] == "high" for row in available) if available else None),
        suggested_reorder_units=(sum(row["suggested_reorder_units"] for row in available) if available else None),
        evaluation_method=EVALUATION_METHOD,
        products=results,
    )


@router.get("/products/{product_id}", response_model=ProductForecastDetail)
def get_product_forecast(
    product_id: int,
    horizon_days: Literal[7, 15, 30] = Query(default=7),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
    company: Company = Depends(get_current_company),
) -> ProductForecastDetail:
    product = db.scalar(
        select(Product).where(
            Product.id == product_id,
            Product.company_id == company.id,
            Product.is_active.is_(True),
        )
    )
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    today = datetime.now(UTC).date()
    observations = _recent_observations(db, [product_id], today)
    stats = _observation_stats(db, [product_id]).get(product_id, (0, None))
    result, history, future = forecast_product(
        product, observations, horizon_days, today, stats[0], stats[1]
    )
    return ProductForecastDetail(**result, demand_history=history, daily_forecast=future)


@router.post("/demand", response_model=DemandImportResult, status_code=status.HTTP_201_CREATED)
def record_demand_observations(
    payload: DemandObservationBatch,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    company: Company = Depends(get_current_company),
) -> DemandImportResult:
    """Record actual daily demand imported from a verified sales source."""
    skus = {row.sku.casefold() for row in payload.observations}
    products = list(
        db.scalars(
            select(Product).where(
                Product.company_id == company.id,
                Product.is_active.is_(True),
                func.lower(Product.sku).in_(skus),
            )
        )
    )
    by_sku = {product.sku.casefold(): product for product in products}
    if len(by_sku) != len(products):
        raise HTTPException(status_code=409, detail="Product SKUs must be unique without regard to letter case for demand imports")
    missing = sorted(skus - set(by_sku))
    if missing:
        raise HTTPException(status_code=404, detail="One or more active product SKUs were not found")

    product_days = [(by_sku[row.sku.casefold()].id, row.demand_date) for row in payload.observations]
    existing = set(
        db.execute(
            select(DemandObservation.product_id, DemandObservation.demand_date).where(
                DemandObservation.company_id == company.id,
                DemandObservation.product_id.in_({product_id for product_id, _ in product_days}),
                DemandObservation.demand_date.in_({day for _, day in product_days}),
            )
        ).all()
    )
    if any(key in existing for key in product_days):
        raise HTTPException(status_code=409, detail="Demand already exists for one or more product dates")

    observations = [
        DemandObservation(
            product_id=by_sku[row.sku.casefold()].id,
            company_id=company.id,
            demand_date=row.demand_date,
            units=row.units,
            source=row.source,
            recorded_by=user.id,
        )
        for row in payload.observations
    ]
    db.add_all(observations)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Demand already exists for one or more product dates") from exc

    dates = [row.demand_date for row in payload.observations]
    return DemandImportResult(
        imported_count=len(observations), earliest_date=min(dates), latest_date=max(dates)
    )

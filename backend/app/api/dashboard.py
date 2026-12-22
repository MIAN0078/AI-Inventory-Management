from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import and_, case, func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_company, get_current_user
from app.db.session import get_db
from app.models import Company, Product, StockAdjustment, User
from app.schemas import InventorySummary, InventoryTrendPoint, ProductRead, StockMovementSummary, TopProductSummary

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=InventorySummary)
def get_inventory_summary(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
    company: Company = Depends(get_current_company),
) -> InventorySummary:
    active_filter = and_(Product.is_active.is_(True), Product.company_id == company.id)
    low_filter = and_(Product.quantity_on_hand > 0, Product.quantity_on_hand <= Product.reorder_level)
    value_expression = Product.quantity_on_hand * Product.unit_price

    totals = db.execute(
        select(
            func.count(Product.id),
            func.coalesce(func.sum(Product.quantity_on_hand), 0),
            func.coalesce(func.sum(value_expression), Decimal("0.00")),
            func.coalesce(func.sum(case((low_filter, 1), else_=0)), 0),
            func.coalesce(func.sum(case((Product.quantity_on_hand == 0, 1), else_=0)), 0),
        ).where(active_filter)
    ).one()
    total_products, total_units, inventory_value, low_count, out_count = totals

    top_products = list(
        db.scalars(
            select(Product)
            .where(active_filter)
            .order_by(value_expression.desc(), Product.id)
            .limit(5)
        )
    )
    replenishment = list(
        db.scalars(
            select(Product)
            .where(active_filter, Product.quantity_on_hand <= Product.reorder_level)
            .order_by(Product.quantity_on_hand, Product.name, Product.id)
            .limit(8)
        )
    )
    period_start = datetime.now(UTC) - timedelta(days=30)
    period_totals = db.execute(
        select(
            func.coalesce(
                func.sum(case((StockAdjustment.delta > 0, StockAdjustment.delta), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(case((StockAdjustment.delta < 0, -StockAdjustment.delta), else_=0)),
                0,
            ),
            func.count(StockAdjustment.id),
        )
        .join(Product, Product.id == StockAdjustment.product_id)
        .where(
            Product.company_id == company.id,
            StockAdjustment.company_id == company.id,
            Product.is_active.is_(True),
            StockAdjustment.created_at >= period_start,
        )
    ).one()
    movement_rows = db.execute(
        select(
            StockAdjustment.id,
            StockAdjustment.product_id,
            Product.name,
            Product.sku,
            User.email,
            StockAdjustment.delta,
            StockAdjustment.quantity_after,
            StockAdjustment.reason,
            StockAdjustment.created_at,
        )
        .join(Product, Product.id == StockAdjustment.product_id)
        .outerjoin(User, User.id == StockAdjustment.user_id)
        .where(Product.company_id == company.id, StockAdjustment.company_id == company.id, Product.is_active.is_(True))
        .order_by(StockAdjustment.created_at.desc(), StockAdjustment.id.desc())
        .limit(8)
    ).all()

    # Reconstruct snapshots from live quantities and recorded adjustments.
    # Return an empty series when history is absent; no chart values are fabricated.
    today = datetime.now(UTC).date()
    trend_start = today - timedelta(days=29)
    trend_start_at = datetime.combine(trend_start, time.min, tzinfo=UTC)
    trend_products = list(db.scalars(select(Product).where(active_filter)))
    daily_delta_rows = db.execute(
        select(StockAdjustment.product_id, func.date(StockAdjustment.created_at), func.sum(StockAdjustment.delta))
        .join(Product, Product.id == StockAdjustment.product_id)
        .where(
            Product.company_id == company.id,
            StockAdjustment.company_id == company.id,
            Product.is_active.is_(True),
            StockAdjustment.created_at >= trend_start_at,
        )
        .group_by(StockAdjustment.product_id, func.date(StockAdjustment.created_at))
    ).all()
    daily_deltas: dict[tuple[int, date], int] = {}
    for product_id, movement_day, delta in daily_delta_rows:
        if isinstance(movement_day, datetime):
            movement_day = movement_day.date()
        elif isinstance(movement_day, str):
            movement_day = date.fromisoformat(movement_day)
        daily_deltas[(product_id, movement_day)] = int(delta)

    inventory_trend: list[InventoryTrendPoint] = []
    if daily_deltas:
        reconstructed = {product.id: product.quantity_on_hand for product in trend_products}
        for day_offset in range(30):
            chart_day = today - timedelta(days=day_offset)
            if chart_day < today:
                next_day = chart_day + timedelta(days=1)
                for product in trend_products:
                    reconstructed[product.id] -= daily_deltas.get((product.id, next_day), 0)
            units = 0
            value = Decimal("0.00")
            for product in trend_products:
                created_day = product.created_at.date()
                quantity = max(0, reconstructed[product.id]) if created_day <= chart_day else 0
                units += quantity
                value += product.unit_price * quantity
            inventory_trend.append(
                InventoryTrendPoint(date=chart_day.isoformat(), total_units=units, inventory_value=value)
            )
        inventory_trend.reverse()

    movements = [
        StockMovementSummary(
            id=row.id,
            product_id=row.product_id,
            product_name=row.name,
            sku=row.sku,
            user_email=row.email,
            delta=row.delta,
            quantity_after=row.quantity_after,
            reason=row.reason,
            created_at=row.created_at,
        )
        for row in movement_rows
    ]

    return InventorySummary(
        total_products=total_products,
        total_units=total_units,
        inventory_value=inventory_value,
        average_unit_value=(inventory_value / total_units if total_units else Decimal("0.00")),
        stock_received_30d=period_totals[0],
        stock_removed_30d=period_totals[1],
        movements_30d=period_totals[2],
        healthy_products=total_products - low_count - out_count,
        low_stock_products=low_count,
        out_of_stock_products=out_count,
        recent_movements=movements,
        top_products=[
            TopProductSummary(
                **ProductRead.model_validate(product).model_dump(),
                inventory_value=product.unit_price * product.quantity_on_hand,
            )
            for product in top_products
        ],
        replenishment=[ProductRead.model_validate(product) for product in replenishment],
        inventory_trend_30d=inventory_trend,
    )

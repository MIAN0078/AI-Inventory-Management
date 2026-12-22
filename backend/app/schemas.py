from datetime import date, datetime, timezone
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models import CompanyStatus, UserRole

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class CompanyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    legal_name: str | None = Field(default=None, max_length=200)

    @field_validator("name", "legal_name")
    @classmethod
    def strip_company_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("must not be blank")
        return cleaned


class CompanyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    legal_name: str | None = Field(default=None, max_length=200)
    status: CompanyStatus | None = None
    settings: dict[str, str] | None = None

    @field_validator("name", "legal_name")
    @classmethod
    def strip_company_update_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("must not be blank")
        return cleaned

    @field_validator("settings")
    @classmethod
    def validate_company_settings(cls, value: dict[str, str] | None) -> dict[str, str] | None:
        if value is None:
            return None
        allowed = {"currency_code", "timezone", "date_format"}
        if set(value) - allowed:
            raise ValueError("settings contain unsupported keys")
        if any(not isinstance(item, str) or not item.strip() for item in value.values()):
            raise ValueError("setting values must be non-empty strings")
        if "currency_code" in value and (
            len(value["currency_code"]) != 3 or not value["currency_code"].isalpha()
        ):
            raise ValueError("currency_code must be a 3-letter code")
        if "timezone" in value and len(value["timezone"]) > 80:
            raise ValueError("timezone is too long")
        if "date_format" in value and len(value["date_format"]) > 32:
            raise ValueError("date_format is too long")
        return {key: item.strip() for key, item in value.items()}

    @model_validator(mode="after")
    def require_a_change(self):
        if not self.model_fields_set:
            raise ValueError("at least one field is required")
        return self


class CompanyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    legal_name: str | None
    status: CompanyStatus
    settings: dict[str, str]
    created_at: datetime
    updated_at: datetime


class CompanyListItem(CompanyRead):
    role: UserRole


class CompanyMembershipRead(BaseModel):
    user_id: int
    email: str
    role: UserRole
    is_active: bool
    created_at: datetime


class CompanyMemberCreate(BaseModel):
    email: str = Field(min_length=3, max_length=254, pattern=EMAIL_PATTERN)
    role: UserRole = UserRole.STAFF

    @field_validator("email")
    @classmethod
    def normalize_member_email(cls, value: str) -> str:
        return value.strip().lower()


class CompanyMembershipUpdate(BaseModel):
    role: UserRole | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def require_a_change(self):
        if not self.model_fields_set:
            raise ValueError("at least one field is required")
        return self


class UserCreate(BaseModel):
    email: str = Field(min_length=3, max_length=254, pattern=EMAIL_PATTERN)
    password: str = Field(min_length=12, max_length=128)
    role: UserRole = UserRole.STAFF


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    role: UserRole
    is_active: bool
    created_at: datetime
    company_id: int | None = None


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254, pattern=EMAIL_PATTERN)
    password: str = Field(min_length=1, max_length=128)


class SessionResponse(BaseModel):
    user: UserRead
    active_company: CompanyRead


class ProductCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=5000)
    category: str | None = Field(default=None, max_length=100)
    unit_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    cost_price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    supplier_name: str | None = Field(default=None, max_length=160)
    initial_stock: int = Field(default=0, ge=0, strict=True)
    reorder_level: int = Field(default=0, ge=0, strict=True)

    @field_validator("sku", "name", "category", "supplier_name")
    @classmethod
    def strip_nonempty_text(cls, value: str | None) -> str | None:
        if value is None:
            return value
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("must not be blank")
        return cleaned


class ProductUpdate(BaseModel):
    sku: str | None = Field(default=None, min_length=1, max_length=64)
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=5000)
    category: str | None = Field(default=None, max_length=100)
    unit_price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    cost_price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    supplier_name: str | None = Field(default=None, max_length=160)
    reorder_level: int | None = Field(default=None, ge=0, strict=True)
    is_active: bool | None = None

    @field_validator("sku", "name", "category", "supplier_name")
    @classmethod
    def strip_nonempty_text(cls, value: str | None) -> str | None:
        if value is None:
            return value
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("must not be blank")
        return cleaned

    @model_validator(mode="after")
    def reject_null_for_required_fields(self):
        for field in ("sku", "name", "unit_price", "reorder_level", "is_active"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class ProductRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sku: str
    name: str
    description: str | None
    category: str | None
    unit_price: Decimal
    cost_price: Decimal | None
    supplier_name: str | None
    quantity_on_hand: int
    reorder_level: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class StockAdjustmentCreate(BaseModel):
    delta: int = Field(strict=True)
    reason: str = Field(min_length=1, max_length=250)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("reason must not be blank")
        return cleaned

    @field_validator("delta")
    @classmethod
    def reject_zero_delta(cls, value: int) -> int:
        if value == 0:
            raise ValueError("delta must not be zero")
        return value


class StockAdjustmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    user_id: int | None
    delta: int
    quantity_after: int
    reason: str
    created_at: datetime


class StockAdjustmentHistoryRead(BaseModel):
    id: int
    product_id: int
    user_id: int | None
    user_email: str | None
    delta: int
    quantity_after: int
    reason: str
    created_at: datetime


class StockMovementSummary(BaseModel):
    id: int
    product_id: int
    product_name: str
    sku: str
    user_email: str | None
    delta: int
    quantity_after: int
    reason: str
    created_at: datetime


class TopProductSummary(ProductRead):
    inventory_value: Decimal


class InventoryTrendPoint(BaseModel):
    date: str
    total_units: int
    inventory_value: Decimal


class InventorySummary(BaseModel):
    total_products: int
    total_units: int
    inventory_value: Decimal
    average_unit_value: Decimal
    stock_received_30d: int
    stock_removed_30d: int
    movements_30d: int
    healthy_products: int
    low_stock_products: int
    out_of_stock_products: int
    recent_movements: list[StockMovementSummary]
    top_products: list[TopProductSummary]
    replenishment: list[ProductRead]
    inventory_trend_30d: list[InventoryTrendPoint] = Field(default_factory=list)


class DemandObservationInput(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    demand_date: date
    units: int = Field(strict=True, ge=0)
    source: str = Field(min_length=1, max_length=120)

    @field_validator("sku", "source")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("value must not be blank")
        return cleaned

    @field_validator("demand_date")
    @classmethod
    def require_completed_past_day(cls, value: date) -> date:
        if value >= datetime.now(timezone.utc).date():
            raise ValueError("demand_date must be a completed day in the past")
        return value


class DemandObservationBatch(BaseModel):
    observations: list[DemandObservationInput] = Field(min_length=1, max_length=5000)

    @model_validator(mode="after")
    def reject_duplicate_product_days(self):
        keys = [(row.sku.casefold(), row.demand_date) for row in self.observations]
        if len(keys) != len(set(keys)):
            raise ValueError("A batch cannot contain duplicate SKU/date observations")
        return self


class DemandImportResult(BaseModel):
    imported_count: int
    earliest_date: date
    latest_date: date


class ForecastPoint(BaseModel):
    date: date
    actual_units: int | None = None
    predicted_units: float | None = None


class ProductForecast(BaseModel):
    product_id: int
    sku: str
    name: str
    current_stock_units: int
    reorder_level: int
    forecast_status: str
    unavailable_reason: str | None = None
    history_days: int
    latest_demand_date: date | None = None
    horizon_days: int
    predicted_demand_units: float | None = None
    estimated_stock_after_horizon: float | None = None
    uncovered_demand_units: float | None = None
    stockout_risk: str | None = None
    suggested_reorder_units: int | None = None
    evaluation_holdout_days: int | None = None
    evaluation_mae_units: float | None = None
    evaluation_wape_percent: float | None = None


class ForecastSummary(BaseModel):
    model_name: str
    model_version: str
    model_status: str
    horizon_days: int
    total_active_products: int
    forecastable_products: int
    unavailable_products: int
    demand_observation_count: int
    latest_demand_date: date | None
    predicted_demand_units: float | None
    high_stockout_risk_products: int | None
    suggested_reorder_units: int | None
    evaluation_method: str
    products: list[ProductForecast]


class ProductForecastDetail(ProductForecast):
    demand_history: list[ForecastPoint]
    daily_forecast: list[ForecastPoint]

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models import PurchaseOrderStatus


class PurchaseOrderItemCreate(BaseModel):
    product_id: int = Field(gt=0)
    ordered_quantity: int = Field(gt=0)
    unit_cost: Decimal = Field(ge=0, max_digits=12, decimal_places=2)


class PurchaseOrderCreate(BaseModel):
    supplier_id: int = Field(gt=0)
    order_number: str = Field(min_length=1, max_length=40)
    order_date: date
    expected_date: date | None = None
    notes: str | None = None
    items: list[PurchaseOrderItemCreate] = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def validate_dates(self):
        if self.expected_date and self.expected_date < self.order_date:
            raise ValueError("Expected date cannot be before order date")
        return self


class PurchaseOrderItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    ordered_quantity: int
    received_quantity: int
    unit_cost: Decimal


class PurchaseOrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    supplier_id: int
    order_number: str
    status: PurchaseOrderStatus
    order_date: date
    expected_date: date | None
    notes: str | None
    total_amount: Decimal
    items: list[PurchaseOrderItemRead]


class PurchaseOrderStatusUpdate(BaseModel):
    status: PurchaseOrderStatus


class PurchaseReceiptCreate(BaseModel):
    quantity_received: int = Field(gt=0)
    notes: str | None = Field(default=None, max_length=250)


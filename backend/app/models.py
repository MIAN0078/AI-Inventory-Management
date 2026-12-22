from datetime import date, datetime
from decimal import Decimal
from enum import Enum

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum as SqlEnum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class UserRole(str, Enum):
    ADMIN = "ADMIN"
    STAFF = "STAFF"


class CompanyStatus(str, Enum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    legal_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    status: Mapped[CompanyStatus] = mapped_column(
        SqlEnum(CompanyStatus, name="company_status", native_enum=False, length=16),
        default=CompanyStatus.ACTIVE,
        nullable=False,
    )
    settings: Mapped[dict[str, str]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
   

    memberships: Mapped[list["CompanyMembership"]] = relationship(back_populates="company")


class CompanyMembership(Base):
    __tablename__ = "company_memberships"
    __table_args__ = (
        UniqueConstraint("company_id", "user_id", name="uq_company_memberships_company_user"),
        Index("ix_company_memberships_user_active", "user_id", "is_active"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="RESTRICT"), nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        SqlEnum(UserRole, name="membership_role", native_enum=False, length=16), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    company: Mapped[Company] = relationship(back_populates="memberships")
    user: Mapped["User"] = relationship()


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(
        SqlEnum(UserRole, name="user_role", native_enum=False, length=16),
        default=UserRole.STAFF,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    stock_adjustments: Mapped[list["StockAdjustment"]] = relationship(back_populates="user")


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        UniqueConstraint("company_id", "sku", name="uq_products_company_sku"),
        UniqueConstraint("id", "company_id", name="uq_products_id_company"),
        Index("ix_products_company_active", "company_id", "is_active"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="RESTRICT"), nullable=False)
    sku: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(160), index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    cost_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    supplier_name: Mapped[str | None] = mapped_column(String(160), nullable=True, index=True)
    quantity_on_hand: Mapped[int] = mapped_column(Integer, default=0)
    reorder_level: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    adjustments: Mapped[list["StockAdjustment"]] = relationship(
        back_populates="product",
        cascade="all, delete-orphan",
        order_by="StockAdjustment.created_at.desc()",
        foreign_keys="StockAdjustment.product_id",
    )


class StockAdjustment(Base):
    __tablename__ = "stock_adjustments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["product_id", "company_id"],
            ["products.id", "products.company_id"],
            name="fk_stock_adjustments_product_company",
            ondelete="CASCADE",
        ),
        Index("ix_stock_adjustments_product_created_at", "product_id", "created_at", "id"),
        Index("ix_stock_adjustments_created_at_id", "created_at", "id"),
        Index("ix_stock_adjustments_company_created_id", "company_id", "created_at", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), index=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="RESTRICT"), nullable=False)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    delta: Mapped[int] = mapped_column(Integer)
    quantity_after: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(250))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    product: Mapped[Product] = relationship(back_populates="adjustments", foreign_keys=[product_id])
    user: Mapped[User | None] = relationship(back_populates="stock_adjustments")


class DemandObservation(Base):
    """Verified product demand totals captured for one calendar day."""

    __tablename__ = "demand_observations"
    __table_args__ = (
        UniqueConstraint("product_id", "demand_date", name="uq_demand_observations_product_date"),
        ForeignKeyConstraint(
            ["product_id", "company_id"],
            ["products.id", "products.company_id"],
            name="fk_demand_observations_product_company",
            ondelete="CASCADE",
        ),
        CheckConstraint("units >= 0", name="ck_demand_observations_nonnegative_units"),
        Index("ix_demand_observations_date_product", "demand_date", "product_id"),
        Index("ix_demand_observations_company_date_product", "company_id", "demand_date", "product_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), index=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id", ondelete="RESTRICT"), nullable=False)
    demand_date: Mapped[date] = mapped_column(Date, nullable=False)
    units: Mapped[int] = mapped_column(Integer, nullable=False)
    source: Mapped[str] = mapped_column(String(120), nullable=False)
    recorded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    product: Mapped[Product] = relationship(foreign_keys=[product_id])
    recorder: Mapped[User | None] = relationship()

class PurchaseOrderStatus(str, Enum):
    DRAFT = "DRAFT"
    ORDERED = "ORDERED"
    PARTIALLY_RECEIVED = "PARTIALLY_RECEIVED"
    RECEIVED = "RECEIVED"
    CANCELLED = "CANCELLED"


class Supplier(Base):
    __tablename__ = "suppliers"
    __table_args__ = (
        UniqueConstraint("company_id", "name", name="uq_suppliers_company_name"),
        UniqueConstraint("id", "company_id", name="uq_suppliers_id_company"),
        Index("ix_suppliers_company_active", "company_id", "is_active"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    contact_person: Mapped[str | None] = mapped_column(String(160), nullable=True)
    email: Mapped[str | None] = mapped_column(String(254), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"
    __table_args__ = (
        UniqueConstraint("company_id", "order_number", name="uq_purchase_orders_company_number"),
        UniqueConstraint("id", "company_id", name="uq_purchase_orders_id_company"),
        ForeignKeyConstraint(
            ["supplier_id", "company_id"],
            ["suppliers.id", "suppliers.company_id"],
            name="fk_purchase_orders_supplier_company",
            ondelete="RESTRICT",
        ),
        CheckConstraint("total_amount >= 0", name="ck_purchase_orders_nonnegative_total"),
        Index("ix_purchase_orders_company_created", "company_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id", ondelete="RESTRICT"), nullable=False
    )
    supplier_id: Mapped[int] = mapped_column(Integer, nullable=False)
    order_number: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[PurchaseOrderStatus] = mapped_column(
        SqlEnum(
            PurchaseOrderStatus,
            name="purchase_order_status",
            native_enum=False,
            length=24,
        ),
        default=PurchaseOrderStatus.DRAFT,
        nullable=False,
    )
    order_date: Mapped[date] = mapped_column(Date, nullable=False)
    expected_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0.00"), nullable=False
    )
    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    items: Mapped[list["PurchaseOrderItem"]] = relationship(
    back_populates="purchase_order",
    cascade="all, delete-orphan",
)


class PurchaseOrderItem(Base):
    __tablename__ = "purchase_order_items"
    __table_args__ = (
        UniqueConstraint("id", "company_id", name="uq_po_items_id_company"),
        ForeignKeyConstraint(
            ["purchase_order_id", "company_id"],
            ["purchase_orders.id", "purchase_orders.company_id"],
            name="fk_po_items_order_company",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["product_id", "company_id"],
            ["products.id", "products.company_id"],
            name="fk_po_items_product_company",
            ondelete="RESTRICT",
        ),
        CheckConstraint("ordered_quantity > 0", name="ck_po_items_positive_ordered"),
        CheckConstraint("received_quantity >= 0", name="ck_po_items_nonnegative_received"),
        CheckConstraint(
            "received_quantity <= ordered_quantity",
            name="ck_po_items_received_not_over_ordered",
        ),
        CheckConstraint("unit_cost >= 0", name="ck_po_items_nonnegative_cost"),
        Index("ix_po_items_company_order", "company_id", "purchase_order_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id", ondelete="RESTRICT"), nullable=False
    )
    purchase_order_id: Mapped[int] = mapped_column(Integer, nullable=False)
    product_id: Mapped[int] = mapped_column(Integer, nullable=False)
    ordered_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    received_quantity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    purchase_order: Mapped["PurchaseOrder"] = relationship(
    back_populates="items"
)


class PurchaseReceipt(Base):
    __tablename__ = "purchase_receipts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["purchase_order_item_id", "company_id"],
            ["purchase_order_items.id", "purchase_order_items.company_id"],
            name="fk_purchase_receipts_item_company",
            ondelete="RESTRICT",
        ),
        CheckConstraint("quantity_received > 0", name="ck_purchase_receipts_positive_quantity"),
        Index("ix_purchase_receipts_company_created", "company_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(
        ForeignKey("companies.id", ondelete="RESTRICT"), nullable=False
    )
    purchase_order_item_id: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity_received: Mapped[int] = mapped_column(Integer, nullable=False)
    received_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(String(250), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


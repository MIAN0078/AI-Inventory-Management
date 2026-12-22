"""Add company tenancy and backfill the legacy workspace.

Revision ID: 0005_company_tenancy
Revises: 0004_demand_observations

This migration is intentionally forward-only. Its downgrade refuses to remove
tenant ownership or company membership data.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005_company_tenancy"
down_revision: Union[str, None] = "0004_demand_observations"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "companies",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("legal_name", sa.String(length=200), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="ACTIVE"),
        sa.Column("settings", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("status IN ('ACTIVE', 'SUSPENDED')", name="ck_companies_valid_status"),
    )
    op.create_index("ix_companies_name", "companies", ["name"])

    op.create_table(
        "company_memberships",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("company_id", "user_id", name="uq_company_memberships_company_user"),
        sa.CheckConstraint("role IN ('ADMIN', 'STAFF')", name="ck_company_memberships_valid_role"),
    )
    op.create_index("ix_company_memberships_user_active", "company_memberships", ["user_id", "is_active"])

    op.add_column("products", sa.Column("company_id", sa.Integer(), nullable=True))
    op.add_column("stock_adjustments", sa.Column("company_id", sa.Integer(), nullable=True))
    op.add_column("demand_observations", sa.Column("company_id", sa.Integer(), nullable=True))

    connection = op.get_bind()
    legacy_company_id = connection.execute(
        sa.text(
            "INSERT INTO companies (name, status, settings) "
            "VALUES (:name, 'ACTIVE', '{}') RETURNING id"
        ),
        {"name": "Stockwise Legacy"},
    ).scalar_one()

    connection.execute(
        sa.text("UPDATE products SET company_id = :company_id"),
        {"company_id": legacy_company_id},
    )
    connection.execute(
        sa.text(
            "UPDATE stock_adjustments AS movement "
            "SET company_id = product.company_id "
            "FROM products AS product WHERE movement.product_id = product.id"
        )
    )
    connection.execute(
        sa.text(
            "UPDATE demand_observations AS observation "
            "SET company_id = product.company_id "
            "FROM products AS product WHERE observation.product_id = product.id"
        )
    )
    connection.execute(
        sa.text(
            "INSERT INTO company_memberships (company_id, user_id, role, is_active, created_at) "
            "SELECT :company_id, id, role, is_active, created_at FROM users"
        ),
        {"company_id": legacy_company_id},
    )

    op.alter_column("products", "company_id", nullable=False)
    op.alter_column("stock_adjustments", "company_id", nullable=False)
    op.alter_column("demand_observations", "company_id", nullable=False)

    op.create_foreign_key(
        "fk_products_company_id_companies",
        "products",
        "companies",
        ["company_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_stock_adjustments_company_id_companies",
        "stock_adjustments",
        "companies",
        ["company_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_demand_observations_company_id_companies",
        "demand_observations",
        "companies",
        ["company_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_unique_constraint("uq_products_id_company", "products", ["id", "company_id"])
    op.create_foreign_key(
        "fk_stock_adjustments_product_company",
        "stock_adjustments",
        "products",
        ["product_id", "company_id"],
        ["id", "company_id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_demand_observations_product_company",
        "demand_observations",
        "products",
        ["product_id", "company_id"],
        ["id", "company_id"],
        ondelete="CASCADE",
    )

    op.drop_index("ix_products_sku", table_name="products")
    op.create_unique_constraint("uq_products_company_sku", "products", ["company_id", "sku"])
    op.create_index("ix_products_company_active", "products", ["company_id", "is_active"])
    op.create_index(
        "ix_stock_adjustments_company_created_id",
        "stock_adjustments",
        ["company_id", "created_at", "id"],
    )
    op.create_index(
        "ix_demand_observations_company_date_product",
        "demand_observations",
        ["company_id", "demand_date", "product_id"],
    )


def downgrade() -> None:
    raise RuntimeError(
        "0005_company_tenancy is forward-only; a downgrade would discard tenant ownership. "
        "Use a reviewed forward repair migration instead."
    )

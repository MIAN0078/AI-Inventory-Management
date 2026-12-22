"""Store explicitly recorded daily demand observations.

Revision ID: 0004_demand_observations
Revises: 0003_stock_movement_indexes
Create Date: 2026-12-21
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_demand_observations"
down_revision: Union[str, None] = "0003_stock_movement_indexes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "demand_observations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("demand_date", sa.Date(), nullable=False),
        sa.Column("units", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(length=120), nullable=False),
        sa.Column("recorded_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("product_id", "demand_date", name="uq_demand_observations_product_date"),
        sa.CheckConstraint("units >= 0", name="ck_demand_observations_nonnegative_units"),
    )
    op.create_index("ix_demand_observations_product_id", "demand_observations", ["product_id"])
    op.create_index("ix_demand_observations_date_product", "demand_observations", ["demand_date", "product_id"])


def downgrade() -> None:
    op.drop_index("ix_demand_observations_date_product", table_name="demand_observations")
    op.drop_index("ix_demand_observations_product_id", table_name="demand_observations")
    op.drop_table("demand_observations")

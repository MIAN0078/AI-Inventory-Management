"""Index stock movement history and recent activity lookups.

Revision ID: 0003_stock_movement_indexes
Revises: 0002_product_cost_supplier
Create Date: 2026-12-18
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0003_stock_movement_indexes"
down_revision: Union[str, None] = "0002_product_cost_supplier"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "ix_stock_adjustments_product_created_at",
        "stock_adjustments",
        ["product_id", "created_at", "id"],
    )
    op.create_index(
        "ix_stock_adjustments_created_at_id",
        "stock_adjustments",
        ["created_at", "id"],
    )


def downgrade() -> None:
    op.drop_index("ix_stock_adjustments_created_at_id", table_name="stock_adjustments")
    op.drop_index("ix_stock_adjustments_product_created_at", table_name="stock_adjustments")

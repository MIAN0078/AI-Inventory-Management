"""Add optional product cost and supplier details.

Revision ID: 0002_product_cost_supplier
Revises: 0001_initial_inventory
Create Date: 2026-12-18
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_product_cost_supplier"
down_revision: Union[str, None] = "0001_initial_inventory"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("products", sa.Column("cost_price", sa.Numeric(12, 2), nullable=True))
    op.add_column("products", sa.Column("supplier_name", sa.String(length=160), nullable=True))
    op.create_index("ix_products_supplier_name", "products", ["supplier_name"])


def downgrade() -> None:
    op.drop_index("ix_products_supplier_name", table_name="products")
    op.drop_column("products", "supplier_name")
    op.drop_column("products", "cost_price")

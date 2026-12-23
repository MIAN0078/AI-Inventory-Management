"""Opt-in current-head PostgreSQL migration rehearsal on a disposable local database."""

import os
import subprocess
import sys

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError


def test_current_migration_head_preserves_representative_legacy_rows():
    database_url = os.getenv("STOCKWISE_TENANT_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("Set STOCKWISE_TENANT_TEST_DATABASE_URL to a fresh disposable PostgreSQL database")

    parsed = make_url(database_url)
    if (
        parsed.drivername != "postgresql+psycopg"
        or parsed.host not in {"127.0.0.1", "localhost"}
        or parsed.database != "stockwise_phase2_test"
    ):
        pytest.fail("Tenant migration test only accepts loopback stockwise_phase2_test PostgreSQL")

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        if inspect(engine).get_table_names():
            pytest.fail("Refusing to use a non-empty tenant migration test database")

        environment = os.environ.copy()
        environment["DATABASE_URL"] = database_url
        environment["JWT_SECRET_KEY"] = "phase2-isolated-test-key-with-at-least-32-chars"

        def upgrade(target: str) -> None:
            subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", target],
                cwd=os.path.dirname(os.path.dirname(__file__)),
                env=environment,
                check=True,
                capture_output=True,
                text=True,
            )

        upgrade("0004_demand_observations")
        with engine.begin() as connection:
            user_id = connection.execute(
                text(
                    "INSERT INTO users (email, password_hash, role, is_active) "
                    "VALUES ('migration-admin@example.invalid', 'fixture-hash-not-a-credential', 'ADMIN', TRUE) "
                    "RETURNING id"
                )
            ).scalar_one()
            product_id = connection.execute(
                text(
                    "INSERT INTO products (sku, name, unit_price, quantity_on_hand, reorder_level, is_active) "
                    "VALUES ('LEGACY-FIXTURE-1', 'Legacy fixture product', 8.50, 12, 3, TRUE) RETURNING id"
                )
            ).scalar_one()
            adjustment_id = connection.execute(
                text(
                    "INSERT INTO stock_adjustments (product_id, user_id, delta, quantity_after, reason) "
                    "VALUES (:product_id, :user_id, 12, 12, 'Migration fixture opening stock') RETURNING id"
                ),
                {"product_id": product_id, "user_id": user_id},
            ).scalar_one()
            demand_id = connection.execute(
                text(
                    "INSERT INTO demand_observations (product_id, demand_date, units, source, recorded_by) "
                    "VALUES (:product_id, DATE '2026-12-20', 4, 'migration-test-fixture', :user_id) RETURNING id"
                ),
                {"product_id": product_id, "user_id": user_id},
            ).scalar_one()

        upgrade("head")

        with engine.connect() as connection:
            revision = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            assert revision == "386009dbe42a"
            legacy_company_id = connection.execute(
                text("SELECT id FROM companies WHERE name = 'Stockwise Legacy'")
            ).scalar_one()
            expected_procurement_tables = {
                "suppliers",
                "purchase_orders",
                "purchase_order_items",
                "purchase_receipts",
            }
            assert expected_procurement_tables.issubset(set(inspect(engine).get_table_names()))
            assert connection.execute(text("SELECT count(*) FROM users")).scalar_one() == 1
            assert connection.execute(text("SELECT count(*) FROM products")).scalar_one() == 1
            assert connection.execute(text("SELECT count(*) FROM stock_adjustments")).scalar_one() == 1
            assert connection.execute(text("SELECT count(*) FROM demand_observations")).scalar_one() == 1
            assert connection.execute(
                text("SELECT company_id, sku, quantity_on_hand FROM products WHERE id = :id"),
                {"id": product_id},
            ).one() == (legacy_company_id, "LEGACY-FIXTURE-1", 12)
            assert connection.execute(
                text("SELECT company_id, delta, quantity_after FROM stock_adjustments WHERE id = :id"),
                {"id": adjustment_id},
            ).one() == (legacy_company_id, 12, 12)
            assert connection.execute(
                text("SELECT company_id, units, source FROM demand_observations WHERE id = :id"),
                {"id": demand_id},
            ).one() == (legacy_company_id, 4, "migration-test-fixture")
            assert connection.execute(
                text(
                    "SELECT role, is_active FROM company_memberships "
                    "WHERE company_id = :company_id AND user_id = :user_id"
                ),
                {"company_id": legacy_company_id, "user_id": user_id},
            ).one() == ("ADMIN", True)

        with engine.begin() as connection:
            other_company_id = connection.execute(
                text("INSERT INTO companies (name) VALUES ('Isolated second fixture') RETURNING id")
            ).scalar_one()
            with pytest.raises(IntegrityError):
                with connection.begin_nested():
                    connection.execute(
                        text("UPDATE stock_adjustments SET company_id = :other WHERE id = :id"),
                        {"other": other_company_id, "id": adjustment_id},
                    )
    finally:
        engine.dispose()

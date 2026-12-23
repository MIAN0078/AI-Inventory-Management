import os
import subprocess
import sys
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect

CURRENT_ALEMBIC_HEAD = "386009dbe42a"


def test_current_alembic_head_includes_supplier_and_procurement_migration():
    backend_dir = Path(__file__).resolve().parents[1]
    config = Config(str(backend_dir / "alembic.ini"))
    config.set_main_option("script_location", str(backend_dir / "migrations"))

    assert ScriptDirectory.from_config(config).get_current_head() == CURRENT_ALEMBIC_HEAD


def test_sqlite_migration_baseline_upgrades_and_downgrades_on_isolated_database(tmp_path):
    database_path = tmp_path / "migration_safety.sqlite3"
    database_url = f"sqlite:///{database_path.as_posix()}"
    env = os.environ.copy()
    env["DATABASE_URL"] = database_url
    env["JWT_SECRET_KEY"] = "test-only-migration-secret-with-32-characters"

    def run_alembic(*arguments):
        return subprocess.run(
            [sys.executable, "-m", "alembic", *arguments],
            cwd=os.path.dirname(os.path.dirname(__file__)),
            env=env,
            check=True,
            capture_output=True,
            text=True,
        )

    run_alembic("upgrade", "0004_demand_observations")
    engine = create_engine(database_url)
    try:
        expected_tables = {"users", "products", "stock_adjustments", "demand_observations", "alembic_version"}
        assert expected_tables.issubset(set(inspect(engine).get_table_names()))
        with engine.connect() as connection:
            assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one() == "0004_demand_observations"
    finally:
        engine.dispose()

    # Downgrade is intentionally exercised only against this newly-created temporary DB.
    run_alembic("downgrade", "base")
    engine = create_engine(database_url)
    try:
        assert inspect(engine).get_table_names() == ["alembic_version"]
    finally:
        engine.dispose()

    run_alembic("upgrade", "0004_demand_observations")
    engine = create_engine(database_url)
    try:
        assert expected_tables.issubset(set(inspect(engine).get_table_names()))
    finally:
        engine.dispose()

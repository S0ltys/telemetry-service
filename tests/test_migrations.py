from sqlalchemy import create_engine, inspect

from alembic import command
from app.main import alembic_config


def test_migrations_upgrade_downgrade_and_upgrade_again(tmp_path):
    url = f"sqlite:///{tmp_path / 'migrations.db'}"
    config = alembic_config(url)
    engine = create_engine(url)
    try:
        command.upgrade(config, "head")
        assert "telemetry" in inspect(engine).get_table_names()

        command.downgrade(config, "base")
        assert "telemetry" not in inspect(engine).get_table_names()

        command.upgrade(config, "head")
        assert "telemetry" in inspect(engine).get_table_names()
    finally:
        engine.dispose()


def test_models_match_migrations(tmp_path):
    # Fails if someone changes models.py without adding a migration.
    url = f"sqlite:///{tmp_path / 'check.db'}"
    config = alembic_config(url)
    command.upgrade(config, "head")
    command.check(config)

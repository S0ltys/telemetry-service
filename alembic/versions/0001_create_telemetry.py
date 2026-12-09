"""Create the telemetry table.

Revision ID: 0001
Revises:
Create Date: 2026-12-09
"""

import sqlalchemy as sa

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_table(
        "telemetry",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("device_id", sa.String(length=64), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("voltage_v", sa.Float(), nullable=False),
        sa.Column("angles_deg", sa.JSON(), nullable=False),
    )
    op.create_index("ix_telemetry_device_id", "telemetry", ["device_id"])
    op.create_index("ix_telemetry_recorded_at", "telemetry", ["recorded_at"])


def downgrade() -> None:
    op.drop_index("ix_telemetry_recorded_at", table_name="telemetry")
    op.drop_index("ix_telemetry_device_id", table_name="telemetry")
    op.drop_table("telemetry")

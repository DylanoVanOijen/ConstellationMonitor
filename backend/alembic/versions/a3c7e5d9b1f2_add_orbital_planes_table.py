"""add orbital planes table

Revision ID: a3c7e5d9b1f2
Revises: 8b2d8f4a1c3e
Create Date: 2026-12-13 22:18:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a3c7e5d9b1f2"
down_revision: Union[str, Sequence[str], None] = "8b2d8f4a1c3e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "orbital_planes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("shell_id", sa.Integer(), nullable=False),
        sa.Column("plane_number", sa.Integer(), nullable=False),
        sa.Column("raan_deg", sa.Float(), nullable=True),
        sa.Column("inclination_deg", sa.Float(), nullable=True),
        sa.Column("argument_of_perigee_deg", sa.Float(), nullable=True),
        sa.Column("mean_anomaly_offset_deg", sa.Float(), nullable=True),
        sa.Column("planned_satellite_count", sa.Integer(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["shell_id"],
            ["orbital_shells.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("orbital_planes")

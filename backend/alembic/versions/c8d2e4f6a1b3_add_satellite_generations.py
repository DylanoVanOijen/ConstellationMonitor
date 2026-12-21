"""add satellite generations

Adds satellite_generations (a technical spacecraft generation/series per
constellation) and an optional satellites.generation_id.

Safe for existing data: only a new table and a nullable column are
added. Existing satellites keep generation_id = NULL; nothing is
inferred or backfilled. No existing table is dropped or rewritten.

Revision ID: c8d2e4f6a1b3
Revises: b9e4c1d7a2f3
Create Date: 2026-12-21 12:09:21.742328

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c8d2e4f6a1b3"
down_revision: Union[str, Sequence[str], None] = "b9e4c1d7a2f3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "satellite_generations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("constellation_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("designation", sa.String(length=100), nullable=True),
        sa.Column("manufacturer", sa.String(length=200), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("valid_from", sa.Date(), nullable=True),
        sa.Column("valid_until", sa.Date(), nullable=True),
        sa.Column("source_id", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "name = trim(name) AND trim(name) <> ''",
            name="ck_satellite_generations_name_not_blank_and_trimmed",
        ),
        sa.CheckConstraint(
            "valid_from IS NULL OR valid_until IS NULL "
            "OR valid_until >= valid_from",
            name="ck_satellite_generations_valid_period",
        ),
        sa.ForeignKeyConstraint(
            ["constellation_id"],
            ["constellations.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["sources.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        # Its leading column also serves constellation_id lookups, so no
        # separate index on constellation_id is needed.
        sa.UniqueConstraint(
            "constellation_id",
            "name",
            name="uq_satellite_generations_constellation_id_name",
        ),
    )

    # Nullable without a default: a metadata-only change in PostgreSQL,
    # existing rows are not rewritten.
    op.add_column(
        "satellites",
        sa.Column("generation_id", sa.Integer(), nullable=True),
    )
    op.create_index(
        "ix_satellites_generation_id",
        "satellites",
        ["generation_id"],
        unique=False,
    )
    op.create_foreign_key(
        "fk_satellites_generation_id_satellite_generations",
        "satellites",
        "satellite_generations",
        ["generation_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_satellites_generation_id_satellite_generations",
        "satellites",
        type_="foreignkey",
    )
    op.drop_index("ix_satellites_generation_id", table_name="satellites")
    op.drop_column("satellites", "generation_id")
    op.drop_table("satellite_generations")

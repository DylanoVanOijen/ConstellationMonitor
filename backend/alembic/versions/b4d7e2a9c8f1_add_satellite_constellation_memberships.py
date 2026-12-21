"""add satellite constellation memberships

Revision ID: b4d7e2a9c8f1
Revises: a3c7e5d9b1f2
Create Date: 2026-12-14 21:27:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ExcludeConstraint


revision: str = "b4d7e2a9c8f1"
down_revision: Union[str, Sequence[str], None] = "a3c7e5d9b1f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")

    op.create_table(
        "satellite_constellation_memberships",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("satellite_id", sa.Integer(), nullable=False),
        sa.Column("constellation_id", sa.Integer(), nullable=False),
        sa.Column("certainty", sa.String(length=20), nullable=False),
        sa.Column(
            "valid_from",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "valid_until",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column("source_id", sa.Integer(), nullable=True),
        sa.Column(
            "registration_method",
            sa.String(length=50),
            nullable=False,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.CheckConstraint(
            "certainty IN ('confirmed', 'inferred')",
            name="ck_satellite_constellation_membership_certainty",
        ),
        sa.CheckConstraint(
            "valid_until IS NULL OR valid_from < valid_until",
            name="ck_satellite_constellation_membership_valid_period",
        ),
        sa.ForeignKeyConstraint(
            ["satellite_id"],
            ["satellites.id"],
            ondelete="RESTRICT",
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
        ExcludeConstraint(
            ("satellite_id", "="),
            (
                sa.func.tstzrange(
                    sa.column("valid_from"),
                    sa.column("valid_until"),
                    "[)",
                ),
                "&&",
            ),
            using="gist",
            name="ex_satellite_constellation_membership_no_overlap",
        ),
    )


def downgrade() -> None:
    op.drop_table("satellite_constellation_memberships")

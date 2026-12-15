"""add architecture version constraints

Revision ID: d5f6a8b2c1e7
Revises: c2e7a5d9b1f3
Create Date: 2026-12-15 20:44:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d5f6a8b2c1e7"
down_revision: Union[str, Sequence[str], None] = "c2e7a5d9b1f3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _ensure_status_values_are_valid(bind) -> None:
    invalid_count = bind.execute(
        sa.text(
            "SELECT count(*) FROM architecture_versions "
            "WHERE status IS NULL OR status NOT IN "
            "('draft', 'announced', 'planned', "
            "'operational', 'superseded')"
        )
    ).scalar_one()

    if invalid_count:
        raise RuntimeError(
            "Cannot add ck_architecture_version_status: "
            f"{invalid_count} architecture version(s) have an "
            "invalid or NULL status. Resolve these records before "
            "retrying the migration."
        )


def _ensure_valid_periods_are_valid(bind) -> None:
    invalid_count = bind.execute(
        sa.text(
            "SELECT count(*) FROM architecture_versions "
            "WHERE valid_until IS NOT NULL "
            "AND (valid_from IS NULL OR valid_until <= valid_from)"
        )
    ).scalar_one()

    if invalid_count:
        raise RuntimeError(
            "Cannot add ck_architecture_version_valid_period: "
            f"{invalid_count} architecture version(s) have an "
            "invalid validity period. Resolve these records before "
            "retrying the migration."
        )


def upgrade() -> None:
    bind = op.get_bind()
    _ensure_status_values_are_valid(bind)
    _ensure_valid_periods_are_valid(bind)

    op.create_check_constraint(
        "ck_architecture_version_status",
        "architecture_versions",
        "status IN "
        "('draft', 'announced', 'planned', "
        "'operational', 'superseded')",
    )
    op.create_check_constraint(
        "ck_architecture_version_valid_period",
        "architecture_versions",
        "valid_until IS NULL OR "
        "(valid_from IS NOT NULL AND valid_until > valid_from)",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_architecture_version_valid_period",
        "architecture_versions",
        type_="check",
    )
    op.drop_constraint(
        "ck_architecture_version_status",
        "architecture_versions",
        type_="check",
    )

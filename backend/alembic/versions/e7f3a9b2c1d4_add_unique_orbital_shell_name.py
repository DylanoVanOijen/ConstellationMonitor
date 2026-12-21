"""add unique orbital shell name

Revision ID: e7f3a9b2c1d4
Revises: d5f6a8b2c1e7
Create Date: 2026-12-15 21:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e7f3a9b2c1d4"
down_revision: Union[str, Sequence[str], None] = "d5f6a8b2c1e7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _ensure_shell_names_are_unique(bind) -> None:
    duplicate_count = bind.execute(
        sa.text(
            "SELECT count(*) FROM ("
            "SELECT architecture_version_id, name "
            "FROM orbital_shells "
            "GROUP BY architecture_version_id, name "
            "HAVING count(*) > 1"
            ") AS duplicate_shell_names"
        )
    ).scalar_one()

    if duplicate_count:
        raise RuntimeError(
            "Cannot add "
            "uq_orbital_shells_architecture_version_id_name: "
            f"{duplicate_count} duplicate shell name group(s) exist. "
            "Resolve these records before retrying the migration."
        )


def upgrade() -> None:
    bind = op.get_bind()
    _ensure_shell_names_are_unique(bind)

    op.create_unique_constraint(
        "uq_orbital_shells_architecture_version_id_name",
        "orbital_shells",
        ["architecture_version_id", "name"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_orbital_shells_architecture_version_id_name",
        "orbital_shells",
        type_="unique",
    )

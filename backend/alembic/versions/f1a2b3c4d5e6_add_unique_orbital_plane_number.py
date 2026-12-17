"""add unique orbital plane number

Revision ID: f1a2b3c4d5e6
Revises: e7f3a9b2c1d4
Create Date: 2026-12-15 21:25:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f1a2b3c4d5e6"
down_revision: Union[str, Sequence[str], None] = "e7f3a9b2c1d4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _ensure_plane_numbers_are_unique(bind) -> None:
    duplicate_count = bind.execute(
        sa.text(
            "SELECT count(*) FROM ("
            "SELECT shell_id, plane_number "
            "FROM orbital_planes "
            "GROUP BY shell_id, plane_number "
            "HAVING count(*) > 1"
            ") AS duplicate_plane_numbers"
        )
    ).scalar_one()

    if duplicate_count:
        raise RuntimeError(
            "Cannot add "
            "uq_orbital_planes_shell_id_plane_number: "
            f"{duplicate_count} duplicate plane number group(s) exist. "
            "Resolve these records before retrying the migration."
        )


def upgrade() -> None:
    bind = op.get_bind()
    _ensure_plane_numbers_are_unique(bind)

    op.create_unique_constraint(
        "uq_orbital_planes_shell_id_plane_number",
        "orbital_planes",
        ["shell_id", "plane_number"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_orbital_planes_shell_id_plane_number",
        "orbital_planes",
        type_="unique",
    )

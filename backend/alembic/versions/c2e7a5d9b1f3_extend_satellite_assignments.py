"""extend satellite assignments

Revision ID: c2e7a5d9b1f3
Revises: b4d7e2a9c8f1
Create Date: 2026-12-14 22:08:25.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c2e7a5d9b1f3"
down_revision: Union[str, Sequence[str], None] = "b4d7e2a9c8f1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _ensure_valid_from_is_populated(bind) -> None:
    null_count = bind.execute(
        sa.text(
            "SELECT count(*) FROM satellite_assignments "
            "WHERE valid_from IS NULL"
        )
    ).scalar_one()

    if null_count:
        raise RuntimeError(
            "Cannot make satellite_assignments.valid_from NOT NULL: "
            f"{null_count} existing assignment(s) have valid_from NULL. "
            "Resolve these records manually before retrying the migration."
        )


def upgrade() -> None:
    op.add_column(
        "satellite_assignments",
        sa.Column("plane_id", sa.Integer(), nullable=True),
    )
    op.add_column(
        "satellite_assignments",
        sa.Column("certainty", sa.String(length=20), nullable=True),
    )
    op.add_column(
        "satellite_assignments",
        sa.Column("source_id", sa.Integer(), nullable=True),
    )
    op.add_column(
        "satellite_assignments",
        sa.Column(
            "assignment_method",
            sa.String(length=50),
            nullable=True,
        ),
    )
    op.add_column(
        "satellite_assignments",
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=True,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
    )

    op.execute(
        "UPDATE satellite_assignments "
        "SET certainty = 'unknown', "
        "plane_id = NULL, "
        "source_id = NULL, "
        "assignment_method = NULL, "
        "created_at = NULL"
    )

    _ensure_valid_from_is_populated(op.get_bind())

    op.alter_column(
        "satellite_assignments",
        "valid_from",
        existing_type=sa.DateTime(timezone=True),
        nullable=False,
    )
    op.alter_column(
        "satellite_assignments",
        "certainty",
        existing_type=sa.String(length=20),
        nullable=False,
    )

    op.create_unique_constraint(
        "uq_orbital_planes_shell_id_id",
        "orbital_planes",
        ["shell_id", "id"],
    )
    op.create_foreign_key(
        "fk_satellite_assignments_source_id",
        "satellite_assignments",
        "sources",
        ["source_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_satellite_assignments_shell_plane",
        "satellite_assignments",
        "orbital_planes",
        ["shell_id", "plane_id"],
        ["shell_id", "id"],
        ondelete="RESTRICT",
    )

    op.create_check_constraint(
        "ck_satellite_assignment_certainty",
        "satellite_assignments",
        "certainty IN ('confirmed', 'inferred', 'unknown')",
    )
    op.create_check_constraint(
        "ck_satellite_assignment_method",
        "satellite_assignments",
        "assignment_method IS NULL OR assignment_method IN "
        "('manual', 'external_import', 'automated_inference')",
    )
    op.create_check_constraint(
        "ck_satellite_assignment_valid_period",
        "satellite_assignments",
        "valid_until IS NULL OR valid_from < valid_until",
    )
    op.create_check_constraint(
        "ck_satellite_assignment_external_import_source",
        "satellite_assignments",
        "assignment_method IS NULL OR "
        "assignment_method <> 'external_import' OR "
        "source_id IS NOT NULL",
    )
    op.execute(
        sa.text(
            "ALTER TABLE satellite_assignments "
            "ADD CONSTRAINT ex_satellite_assignment_no_overlap "
            "EXCLUDE USING gist "
            "(satellite_id WITH =, "
            "tstzrange(valid_from, valid_until, '[)') WITH &&)"
        )
    )


def downgrade() -> None:
    op.execute(
        sa.text(
            "ALTER TABLE satellite_assignments "
            "DROP CONSTRAINT ex_satellite_assignment_no_overlap"
        )
    )
    op.drop_constraint(
        "ck_satellite_assignment_external_import_source",
        "satellite_assignments",
        type_="check",
    )
    op.drop_constraint(
        "ck_satellite_assignment_valid_period",
        "satellite_assignments",
        type_="check",
    )
    op.drop_constraint(
        "ck_satellite_assignment_method",
        "satellite_assignments",
        type_="check",
    )
    op.drop_constraint(
        "ck_satellite_assignment_certainty",
        "satellite_assignments",
        type_="check",
    )
    op.drop_constraint(
        "fk_satellite_assignments_shell_plane",
        "satellite_assignments",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_satellite_assignments_source_id",
        "satellite_assignments",
        type_="foreignkey",
    )
    op.drop_constraint(
        "uq_orbital_planes_shell_id_id",
        "orbital_planes",
        type_="unique",
    )

    op.drop_column("satellite_assignments", "created_at")
    op.drop_column("satellite_assignments", "assignment_method")
    op.drop_column("satellite_assignments", "source_id")
    op.drop_column("satellite_assignments", "certainty")
    op.drop_column("satellite_assignments", "plane_id")
    op.alter_column(
        "satellite_assignments",
        "valid_from",
        existing_type=sa.DateTime(timezone=True),
        nullable=True,
    )

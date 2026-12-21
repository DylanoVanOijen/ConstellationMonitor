"""add orbital shell and plane checks

Revision ID: a4b5c6d7e8f9
Revises: f1a2b3c4d5e6
Create Date: 2026-12-15 21:35:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a4b5c6d7e8f9"
down_revision: Union[str, Sequence[str], None] = "f1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


_SHELL_CHECKS = (
    (
        "ck_orbital_shells_altitude_km",
        "altitude_km IS NULL OR "
        "(altitude_km > 0 AND altitude_km NOT IN "
        "('NaN', 'Infinity', '-Infinity'))",
        "SELECT count(*) FROM orbital_shells "
        "WHERE altitude_km IS NOT NULL AND "
        "(altitude_km <= 0 OR altitude_km IN "
        "('NaN', 'Infinity', '-Infinity'))",
        "altitude_km",
    ),
    (
        "ck_orbital_shells_inclination_deg",
        "inclination_deg IS NULL OR "
        "(inclination_deg >= 0 AND inclination_deg <= 180 "
        "AND inclination_deg NOT IN "
        "('NaN', 'Infinity', '-Infinity'))",
        "SELECT count(*) FROM orbital_shells "
        "WHERE inclination_deg IS NOT NULL AND "
        "(inclination_deg < 0 OR inclination_deg > 180 "
        "OR inclination_deg IN "
        "('NaN', 'Infinity', '-Infinity'))",
        "inclination_deg",
    ),
    (
        "ck_orbital_shells_eccentricity",
        "eccentricity IS NULL OR "
        "(eccentricity >= 0 AND eccentricity < 1 "
        "AND eccentricity NOT IN "
        "('NaN', 'Infinity', '-Infinity'))",
        "SELECT count(*) FROM orbital_shells "
        "WHERE eccentricity IS NOT NULL AND "
        "(eccentricity < 0 OR eccentricity >= 1 "
        "OR eccentricity IN "
        "('NaN', 'Infinity', '-Infinity'))",
        "eccentricity",
    ),
    (
        "ck_orbital_shells_plane_count",
        "plane_count IS NULL OR plane_count > 0",
        "SELECT count(*) FROM orbital_shells "
        "WHERE plane_count IS NOT NULL AND plane_count <= 0",
        "plane_count",
    ),
    (
        "ck_orbital_shells_satellites_per_plane",
        "satellites_per_plane IS NULL OR "
        "satellites_per_plane >= 0",
        "SELECT count(*) FROM orbital_shells "
        "WHERE satellites_per_plane IS NOT NULL "
        "AND satellites_per_plane < 0",
        "satellites_per_plane",
    ),
    (
        "ck_orbital_shells_planned_satellite_count",
        "planned_satellite_count IS NULL OR "
        "planned_satellite_count >= 0",
        "SELECT count(*) FROM orbital_shells "
        "WHERE planned_satellite_count IS NOT NULL "
        "AND planned_satellite_count < 0",
        "planned_satellite_count",
    ),
    (
        "ck_orbital_shells_raan_spacing_deg",
        "raan_spacing_deg IS NULL OR "
        "(raan_spacing_deg >= 0 AND raan_spacing_deg < 360 "
        "AND raan_spacing_deg NOT IN "
        "('NaN', 'Infinity', '-Infinity'))",
        "SELECT count(*) FROM orbital_shells "
        "WHERE raan_spacing_deg IS NOT NULL AND "
        "(raan_spacing_deg < 0 OR raan_spacing_deg >= 360 "
        "OR raan_spacing_deg IN "
        "('NaN', 'Infinity', '-Infinity'))",
        "raan_spacing_deg",
    ),
    (
        "ck_orbital_shells_mean_anomaly_spacing_deg",
        "mean_anomaly_spacing_deg IS NULL OR "
        "(mean_anomaly_spacing_deg >= 0 "
        "AND mean_anomaly_spacing_deg < 360 "
        "AND mean_anomaly_spacing_deg NOT IN "
        "('NaN', 'Infinity', '-Infinity'))",
        "SELECT count(*) FROM orbital_shells "
        "WHERE mean_anomaly_spacing_deg IS NOT NULL AND "
        "(mean_anomaly_spacing_deg < 0 "
        "OR mean_anomaly_spacing_deg >= 360 "
        "OR mean_anomaly_spacing_deg IN "
        "('NaN', 'Infinity', '-Infinity'))",
        "mean_anomaly_spacing_deg",
    ),
    (
        "ck_orbital_shells_name_not_blank_and_trimmed",
        "name = trim(name) AND trim(name) <> ''",
        "SELECT count(*) FROM orbital_shells "
        "WHERE name IS NULL OR trim(name) <> name "
        "OR trim(name) = ''",
        "name",
    ),
)


_PLANE_CHECKS = (
    (
        "ck_orbital_planes_plane_number",
        "plane_number >= 1",
        "SELECT count(*) FROM orbital_planes "
        "WHERE plane_number < 1",
        "plane_number",
    ),
    (
        "ck_orbital_planes_raan_deg",
        "raan_deg IS NULL OR "
        "(raan_deg >= 0 AND raan_deg < 360 "
        "AND raan_deg NOT IN "
        "('NaN', 'Infinity', '-Infinity'))",
        "SELECT count(*) FROM orbital_planes "
        "WHERE raan_deg IS NOT NULL AND "
        "(raan_deg < 0 OR raan_deg >= 360 "
        "OR raan_deg IN "
        "('NaN', 'Infinity', '-Infinity'))",
        "raan_deg",
    ),
    (
        "ck_orbital_planes_inclination_deg",
        "inclination_deg IS NULL OR "
        "(inclination_deg >= 0 AND inclination_deg <= 180 "
        "AND inclination_deg NOT IN "
        "('NaN', 'Infinity', '-Infinity'))",
        "SELECT count(*) FROM orbital_planes "
        "WHERE inclination_deg IS NOT NULL AND "
        "(inclination_deg < 0 OR inclination_deg > 180 "
        "OR inclination_deg IN "
        "('NaN', 'Infinity', '-Infinity'))",
        "inclination_deg",
    ),
    (
        "ck_orbital_planes_argument_of_perigee_deg",
        "argument_of_perigee_deg IS NULL OR "
        "(argument_of_perigee_deg >= 0 "
        "AND argument_of_perigee_deg < 360 "
        "AND argument_of_perigee_deg NOT IN "
        "('NaN', 'Infinity', '-Infinity'))",
        "SELECT count(*) FROM orbital_planes "
        "WHERE argument_of_perigee_deg IS NOT NULL AND "
        "(argument_of_perigee_deg < 0 "
        "OR argument_of_perigee_deg >= 360 "
        "OR argument_of_perigee_deg IN "
        "('NaN', 'Infinity', '-Infinity'))",
        "argument_of_perigee_deg",
    ),
    (
        "ck_orbital_planes_mean_anomaly_offset_deg",
        "mean_anomaly_offset_deg IS NULL OR "
        "(mean_anomaly_offset_deg >= 0 "
        "AND mean_anomaly_offset_deg < 360 "
        "AND mean_anomaly_offset_deg NOT IN "
        "('NaN', 'Infinity', '-Infinity'))",
        "SELECT count(*) FROM orbital_planes "
        "WHERE mean_anomaly_offset_deg IS NOT NULL AND "
        "(mean_anomaly_offset_deg < 0 "
        "OR mean_anomaly_offset_deg >= 360 "
        "OR mean_anomaly_offset_deg IN "
        "('NaN', 'Infinity', '-Infinity'))",
        "mean_anomaly_offset_deg",
    ),
    (
        "ck_orbital_planes_planned_satellite_count",
        "planned_satellite_count IS NULL OR "
        "planned_satellite_count >= 0",
        "SELECT count(*) FROM orbital_planes "
        "WHERE planned_satellite_count IS NOT NULL "
        "AND planned_satellite_count < 0",
        "planned_satellite_count",
    ),
)


def _ensure_existing_data_is_valid(bind) -> None:
    for constraint_name, _, precheck_sql, column in (
        *_SHELL_CHECKS,
        *_PLANE_CHECKS,
    ):
        invalid_count = bind.execute(
            sa.text(precheck_sql)
        ).scalar_one()
        if invalid_count:
            raise RuntimeError(
                f"Cannot add {constraint_name}: "
                f"{invalid_count} existing row(s) have an invalid "
                f"{column} value. Resolve these records before "
                "retrying the migration."
            )


def upgrade() -> None:
    bind = op.get_bind()
    _ensure_existing_data_is_valid(bind)

    for constraint_name, expression, _, _ in (
        *_SHELL_CHECKS,
        *_PLANE_CHECKS,
    ):
        table_name = (
            "orbital_shells"
            if constraint_name.startswith("ck_orbital_shells")
            else "orbital_planes"
        )
        op.create_check_constraint(
            constraint_name,
            table_name,
            expression,
        )


def downgrade() -> None:
    for constraint_name, _, _, _ in reversed(
        (*_SHELL_CHECKS, *_PLANE_CHECKS)
    ):
        table_name = (
            "orbital_shells"
            if constraint_name.startswith("ck_orbital_shells")
            else "orbital_planes"
        )
        op.drop_constraint(
            constraint_name,
            table_name,
            type_="check",
        )

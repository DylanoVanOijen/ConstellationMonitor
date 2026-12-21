
from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    Text,
    UniqueConstraint,
    column,
    func,
)
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Satellite(Base):
    __tablename__ = "satellites"

    id: Mapped[int] = mapped_column(primary_key=True)

    norad_catalog_id: Mapped[int | None] = mapped_column(
        Integer,
        unique=True,
        index=True
    )

    name: Mapped[str] = mapped_column(String(150))

    international_designator: Mapped[str | None] = mapped_column(
        String(30)
    )

    object_type: Mapped[str | None] = mapped_column(String(50))

    launch_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    decay_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    # Optional spacecraft generation. NULL means "unknown / not recorded";
    # generations are never inferred from names or NORAD IDs.
    generation_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "satellite_generations.id",
            ondelete="RESTRICT",
            name="fk_satellites_generation_id_satellite_generations",
        ),
        index=True,
    )

    generation: Mapped["SatelliteGeneration | None"] = relationship(
        back_populates="satellites"
    )

    assignments: Mapped[list["SatelliteAssignment"]] = relationship(
        back_populates="satellite"
    )

    constellation_memberships: Mapped[
        list["SatelliteConstellationMembership"]
    ] = relationship(back_populates="satellite")

    tle_records: Mapped[list["TLERecord"]] = relationship(
        back_populates="satellite",
        cascade="all, delete-orphan"
    )


class SatelliteAssignment(Base):
    __tablename__ = "satellite_assignments"

    __table_args__ = (
        CheckConstraint(
            "certainty IN ('confirmed', 'inferred', 'unknown')",
            name="ck_satellite_assignment_certainty",
        ),
        CheckConstraint(
            "assignment_method IS NULL OR assignment_method IN "
            "('manual', 'external_import', 'automated_inference')",
            name="ck_satellite_assignment_method",
        ),
        CheckConstraint(
            "valid_until IS NULL OR valid_from < valid_until",
            name="ck_satellite_assignment_valid_period",
        ),
        CheckConstraint(
            "assignment_method IS NULL OR "
            "assignment_method <> 'external_import' OR "
            "source_id IS NOT NULL",
            name="ck_satellite_assignment_external_import_source",
        ),
        ForeignKeyConstraint(
            ["shell_id", "plane_id"],
            ["orbital_planes.shell_id", "orbital_planes.id"],
            ondelete="RESTRICT",
            name="fk_satellite_assignments_shell_plane",
        ),
        ExcludeConstraint(
            ("satellite_id", "="),
            (
                func.tstzrange(
                    column("valid_from"),
                    column("valid_until"),
                    "[)",
                ),
                "&&",
            ),
            using="gist",
            name="ex_satellite_assignment_no_overlap",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    satellite_id: Mapped[int] = mapped_column(
        ForeignKey("satellites.id")
    )

    shell_id: Mapped[int] = mapped_column(
        ForeignKey("orbital_shells.id")
    )

    plane_id: Mapped[int | None] = mapped_column(Integer)

    # active, historical, tentative
    status: Mapped[str] = mapped_column(String(30))

    valid_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )

    valid_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    notes: Mapped[str | None] = mapped_column(Text)

    certainty: Mapped[str] = mapped_column(String(20))

    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("sources.id", ondelete="RESTRICT")
    )

    assignment_method: Mapped[str | None] = mapped_column(String(50))

    created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )

    satellite: Mapped["Satellite"] = relationship(
        back_populates="assignments"
    )

    shell: Mapped["OrbitalShell"] = relationship(
        back_populates="assignments"
    )

    plane: Mapped["OrbitalPlane | None"] = relationship(
        overlaps="assignments,shell"
    )

    source: Mapped["Source | None"] = relationship()


class SatelliteConstellationMembership(Base):
    __tablename__ = "satellite_constellation_memberships"

    __table_args__ = (
        CheckConstraint(
            "certainty IN ('confirmed', 'inferred')",
            name="ck_satellite_constellation_membership_certainty",
        ),
        CheckConstraint(
            "valid_until IS NULL OR valid_from < valid_until",
            name="ck_satellite_constellation_membership_valid_period",
        ),
        ExcludeConstraint(
            ("satellite_id", "="),
            (
                func.tstzrange(
                    column("valid_from"),
                    column("valid_until"),
                    "[)",
                ),
                "&&",
            ),
            using="gist",
            name="ex_satellite_constellation_membership_no_overlap",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    satellite_id: Mapped[int] = mapped_column(
        ForeignKey("satellites.id", ondelete="RESTRICT")
    )

    constellation_id: Mapped[int] = mapped_column(
        ForeignKey("constellations.id", ondelete="RESTRICT")
    )

    certainty: Mapped[str] = mapped_column(String(20))

    valid_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )

    valid_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("sources.id", ondelete="RESTRICT")
    )

    registration_method: Mapped[str] = mapped_column(String(50))

    notes: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

    satellite: Mapped["Satellite"] = relationship(
        back_populates="constellation_memberships"
    )

    constellation: Mapped["Constellation"] = relationship(
        back_populates="satellite_memberships"
    )

    source: Mapped["Source | None"] = relationship()


class TLERecord(Base):
    __tablename__ = "tle_records"

    __table_args__ = (
        UniqueConstraint(
            "satellite_id",
            "epoch",
            "line1",
            name="uq_tle_satellite_epoch_line1"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    satellite_id: Mapped[int] = mapped_column(
        ForeignKey("satellites.id")
    )

    epoch: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True
    )

    line1: Mapped[str] = mapped_column(String(69))
    line2: Mapped[str] = mapped_column(String(69))

    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("sources.id")
    )

    retrieved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow
    )

    satellite: Mapped["Satellite"] = relationship(
        back_populates="tle_records"
    )

    source: Mapped["Source"] = relationship()

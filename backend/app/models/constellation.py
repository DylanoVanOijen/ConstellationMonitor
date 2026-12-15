
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    String,
    Text,
    Float,
    Integer,
    ForeignKey,
    DateTime,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class ConstellationCategory(Base):
    __tablename__ = "constellation_categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True)

    constellations: Mapped[list["Constellation"]] = relationship(
        back_populates="category"
    )


class Constellation(Base):
    __tablename__ = "constellations"

    id: Mapped[int] = mapped_column(primary_key=True)

    name: Mapped[str] = mapped_column(String(150))
    slug: Mapped[str] = mapped_column(String(150), unique=True)

    operator: Mapped[str | None] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    website: Mapped[str | None] = mapped_column(String(500))

    category_id: Mapped[int] = mapped_column(
        ForeignKey("constellation_categories.id")
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow
    )

    category: Mapped["ConstellationCategory"] = relationship(
        back_populates="constellations"
    )

    architecture_versions: Mapped[list["ArchitectureVersion"]] = relationship(
        back_populates="constellation",
        cascade="all, delete-orphan"
    )

    satellite_memberships: Mapped[
        list["SatelliteConstellationMembership"]
    ] = relationship(back_populates="constellation")


class ArchitectureVersion(Base):
    __tablename__ = "architecture_versions"

    __table_args__ = (
        CheckConstraint(
            "status IN "
            "('draft', 'announced', 'planned', "
            "'operational', 'superseded')",
            name="ck_architecture_version_status",
        ),
        CheckConstraint(
            "valid_until IS NULL OR "
            "(valid_from IS NOT NULL AND valid_until > valid_from)",
            name="ck_architecture_version_valid_period",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    constellation_id: Mapped[int] = mapped_column(
        ForeignKey("constellations.id")
    )

    name: Mapped[str] = mapped_column(String(150))

    # draft, announced, planned, operational, superseded
    status: Mapped[str] = mapped_column(String(30))

    valid_from: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    valid_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    notes: Mapped[str | None] = mapped_column(Text)

    constellation: Mapped["Constellation"] = relationship(
        back_populates="architecture_versions"
    )

    shells: Mapped[list["OrbitalShell"]] = relationship(
        back_populates="architecture_version",
        cascade="all, delete-orphan"
    )


class OrbitalShell(Base):
    __tablename__ = "orbital_shells"

    id: Mapped[int] = mapped_column(primary_key=True)

    architecture_version_id: Mapped[int] = mapped_column(
        ForeignKey("architecture_versions.id")
    )

    name: Mapped[str] = mapped_column(String(150))

    altitude_km: Mapped[float | None] = mapped_column(Float)
    inclination_deg: Mapped[float | None] = mapped_column(Float)
    eccentricity: Mapped[float | None] = mapped_column(Float)

    orbit_type: Mapped[str | None] = mapped_column(String(50))

    plane_count: Mapped[int | None] = mapped_column(Integer)
    satellites_per_plane: Mapped[int | None] = mapped_column(Integer)

    planned_satellite_count: Mapped[int | None] = mapped_column(Integer)

    raan_spacing_deg: Mapped[float | None] = mapped_column(Float)
    mean_anomaly_spacing_deg: Mapped[float | None] = mapped_column(Float)

    notes: Mapped[str | None] = mapped_column(Text)

    architecture_version: Mapped["ArchitectureVersion"] = relationship(
        back_populates="shells"
    )

    planes: Mapped[list["OrbitalPlane"]] = relationship(
        back_populates="shell",
        cascade="all, delete-orphan"
    )

    assignments: Mapped[list["SatelliteAssignment"]] = relationship(
        back_populates="shell"
    )


class OrbitalPlane(Base):
    __tablename__ = "orbital_planes"

    __table_args__ = (
        UniqueConstraint(
            "shell_id",
            "id",
            name="uq_orbital_planes_shell_id_id",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    shell_id: Mapped[int] = mapped_column(
        ForeignKey("orbital_shells.id")
    )

    plane_number: Mapped[int] = mapped_column(Integer)

    raan_deg: Mapped[float | None] = mapped_column(Float)
    inclination_deg: Mapped[float | None] = mapped_column(Float)
    argument_of_perigee_deg: Mapped[float | None] = mapped_column(Float)
    mean_anomaly_offset_deg: Mapped[float | None] = mapped_column(Float)

    planned_satellite_count: Mapped[int | None] = mapped_column(Integer)
    notes: Mapped[str | None] = mapped_column(Text)

    shell: Mapped["OrbitalShell"] = relationship(back_populates="planes")

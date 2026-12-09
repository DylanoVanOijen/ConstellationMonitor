
from datetime import datetime

from sqlalchemy import (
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

    assignments: Mapped[list["SatelliteAssignment"]] = relationship(
        back_populates="satellite"
    )

    tle_records: Mapped[list["TLERecord"]] = relationship(
        back_populates="satellite",
        cascade="all, delete-orphan"
    )


class SatelliteAssignment(Base):
    __tablename__ = "satellite_assignments"

    id: Mapped[int] = mapped_column(primary_key=True)

    satellite_id: Mapped[int] = mapped_column(
        ForeignKey("satellites.id")
    )

    shell_id: Mapped[int] = mapped_column(
        ForeignKey("orbital_shells.id")
    )

    # active, historical, tentative
    status: Mapped[str] = mapped_column(String(30))

    valid_from: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    valid_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    notes: Mapped[str | None] = mapped_column(Text)

    satellite: Mapped["Satellite"] = relationship(
        back_populates="assignments"
    )

    shell: Mapped["OrbitalShell"] = relationship(
        back_populates="assignments"
    )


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

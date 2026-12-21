from datetime import date, datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class SatelliteGeneration(Base):
    """A technical generation or series of spacecraft (e.g. a block).

    Deliberately independent of ArchitectureVersion: a generation
    describes the spacecraft, an architecture version describes the
    orbital design. Neither is a parent of the other.
    """

    __tablename__ = "satellite_generations"

    __table_args__ = (
        UniqueConstraint(
            "constellation_id",
            "name",
            name="uq_satellite_generations_constellation_id_name",
        ),
        CheckConstraint(
            "name = trim(name) AND trim(name) <> ''",
            name="ck_satellite_generations_name_not_blank_and_trimmed",
        ),
        CheckConstraint(
            "valid_from IS NULL OR valid_until IS NULL "
            "OR valid_until >= valid_from",
            name="ck_satellite_generations_valid_period",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    constellation_id: Mapped[int] = mapped_column(
        ForeignKey("constellations.id", ondelete="RESTRICT")
    )

    name: Mapped[str] = mapped_column(String(150))

    designation: Mapped[str | None] = mapped_column(String(100))

    manufacturer: Mapped[str | None] = mapped_column(String(200))

    description: Mapped[str | None] = mapped_column(Text)

    valid_from: Mapped[date | None] = mapped_column(Date)

    valid_until: Mapped[date | None] = mapped_column(Date)

    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("sources.id", ondelete="RESTRICT")
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )

    constellation: Mapped["Constellation"] = relationship(
        back_populates="satellite_generations"
    )

    # passive_deletes="all": the ORM must never null out
    # satellites.generation_id when a generation is deleted. The database
    # (ON DELETE RESTRICT) then blocks deleting a generation in use.
    satellites: Mapped[list["Satellite"]] = relationship(
        back_populates="generation",
        passive_deletes="all",
    )

    source: Mapped["Source | None"] = relationship()

from sqlalchemy import BigInteger, CHAR, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)

    name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        unique=True,
    )

    organization_type: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )

    country_code: Mapped[str | None] = mapped_column(
        CHAR(2),
        nullable=True,
    )

    website: Mapped[str | None] = mapped_column(Text, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

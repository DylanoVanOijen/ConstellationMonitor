
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from the project root
PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

from datetime import datetime, timezone

from sqlalchemy import select

from app.database import SessionLocal
from app.models.constellation import Constellation, ConstellationCategory

def seed_database():
    with SessionLocal() as session:
        # Define constellation categories
        categories = {
            "navigation": "Navigation",
            "communication": "Communication",
            "earth-observation": "Earth Observation",
            "hybrid": "Hybrid",
        }

        # Create categories if they do not exist
        category_objects = {}

        for slug, name in categories.items():
            category = session.scalar(
                select(ConstellationCategory).where(
                    ConstellationCategory.slug == slug
                )
            )

            if category is None:
                category = ConstellationCategory(
                    name=name,
                    slug=slug,
                )
                session.add(category)
                session.flush()

            category_objects[slug] = category

        # Define example constellations
        constellations = [
            {
                "name": "GPS",
                "slug": "gps",
                "operator": "United States Space Force",
                "category": "navigation",
                "description": "Global Navigation Satellite System operated by the United States.",
            },
            {
                "name": "Galileo",
                "slug": "galileo",
                "operator": "European Union",
                "category": "navigation",
                "description": "European Global Navigation Satellite System.",
            },
            {
                "name": "Starlink",
                "slug": "starlink",
                "operator": "SpaceX",
                "category": "communication",
                "description": "Satellite broadband internet constellation.",
            },
            {
                "name": "ICEYE",
                "slug": "iceye",
                "operator": "ICEYE",
                "category": "earth-observation",
                "description": "Earth observation constellation using synthetic aperture radar (SAR).",
            },
            {
                "name": "IRIS²",
                "slug": "iris2",
                "operator": "European Union",
                "category": "communication",
                "description": "European secure satellite communications constellation.",
            },
            {
                "name": "PWSA",
                "slug": "pwsa",
                "operator": "Space Development Agency",
                "category": "hybrid",
                "description": "Proliferated Warfighter Space Architecture.",
            },
        ]

        # Create constellations if they do not exist
        for data in constellations:
            existing = session.scalar(
                select(Constellation).where(
                    Constellation.slug == data["slug"]
                )
            )

            if existing is None:
                session.add(
                    Constellation(
                        name=data["name"],
                        slug=data["slug"],
                        operator=data["operator"],
                        category_id=category_objects[
                            data["category"]
                        ].id,
                        description=data["description"],
                        created_at=datetime.now(timezone.utc),
                    )
                )

        session.commit()
        print("Database successfully seeded!")


if __name__ == "__main__":
    seed_database()

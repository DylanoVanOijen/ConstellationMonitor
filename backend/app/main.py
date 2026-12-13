from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models.constellation import Constellation
from app.schemas.constellation import ConstellationResponse

app = FastAPI(
    title="Constellation Monitor API",
    description="API for satellite constellation monitoring",
    version="0.1.0"
)

from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def root():
    return {
        "message": "Welcome to Constellation Monitor API",
        "status": "online"
    }


@app.get("/api/health")
def health():
    return {
        "status": "healthy"
    }


@app.get(
    "/api/constellations",
    response_model=list[ConstellationResponse]
)
def get_constellations(db: Session = Depends(get_db)):
    statement = (
        select(Constellation)
        .options(selectinload(Constellation.category))
        .order_by(Constellation.id)
    )

    return db.scalars(statement).all()


@app.get(
    "/api/constellations/{slug}",
    response_model=ConstellationResponse
)
def get_constellation(slug: str, db: Session = Depends(get_db)):
    statement = (
        select(Constellation)
        .where(Constellation.slug == slug)
        .options(selectinload(Constellation.category))
    )

    constellation = db.scalar(statement)

    if constellation is None:
        raise HTTPException(
            status_code=404,
            detail="Constellation not found",
        )

    return constellation
    
    

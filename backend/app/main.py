from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


from fastapi import FastAPI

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


@app.get("/api/constellations")
def get_constellations():
    return [
        {
            "id": 1,
            "name": "GPS",
            "operator": "United States Space Force",
            "category": "Navigation"
        },
        {
            "id": 2,
            "name": "Galileo",
            "operator": "European Union",
            "category": "Navigation"
        },
        {
            "id": 3,
            "name": "Starlink",
            "operator": "SpaceX",
            "category": "Communication"
        }
    ]
    
    

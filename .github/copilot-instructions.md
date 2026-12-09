
# Constellation Monitor - Copilot Instructions

## Project overview

Constellation Monitor is a locally hosted web application for monitoring
and analysing satellite constellations.

The application provides:
- Information about satellite constellations.
- Satellite and orbital data.
- 3D visualisation using CesiumJS.
- Historical deployment timelines.
- Planned constellation architectures.
- Forecasts of future satellite deployments.

## Architecture

The project uses the following architecture:

- Frontend: Next.js, React, TypeScript and Tailwind CSS.
- Backend: Python and FastAPI.
- Database: PostgreSQL with PostGIS.
- ORM: SQLAlchemy 2.
- Database migrations: Alembic.
- Orbit propagation: SGP4.
- Visualisation: CesiumJS.
- Charts: Apache ECharts.
- Deployment: Docker Compose.
- Development environment: WSL2 Ubuntu.

## General development rules

- Keep frontend and backend separate.
- Keep business logic out of frontend components.
- Use the backend API for database access.
- Use TypeScript types for frontend data structures.
- Use Python type hints.
- Prefer small, incremental changes.
- Avoid unnecessary abstractions and dependencies.
- Do not rewrite entire files when a smaller change is sufficient.
- Explain important architectural decisions.
- Add tests when introducing important functionality.

## Satellite data rules

- Keep observed and planned satellite data separate.
- Never represent synthetic planned orbits as real TLE data.
- Preserve the source and retrieval date of external data.
- Track uncertainty where satellite assignments or orbital parameters are uncertain.
- Store historical versions of constellation architectures.
- Use NORAD catalog IDs when available to identify tracked objects.

## Data sources

Potential sources include:
- CelesTrak
- Space-Track
- Official satellite operator publications
- Government and regulatory publications
- Launch records

Do not invent satellite parameters or sources.

## Development workflow

Before making substantial changes:
1. Inspect the existing project structure.
2. Explain the proposed changes.
3. Identify which files will be modified.
4. Implement incrementally.
5. Run relevant tests.
6. Summarise the changes and any remaining issues.

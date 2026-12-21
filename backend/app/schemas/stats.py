from pydantic import BaseModel


# Public dashboard statistics (phase 3.3E.9.6). A public contract on its
# own: there is no admin counterpart, and it inherits from nothing.


class StatsPublicResponse(BaseModel):
    constellations: int
    satellites: int
    organizations: int
    sources: int

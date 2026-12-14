import type {
  ArchitectureVersion,
  Constellation,
  OrbitalPlane,
  OrbitalShell,
  Organization,
  Satellite,
  Source,
} from "@/types/api";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    cache: "no-store",
  });

  if (!response.ok) {
    throw new ApiError(
      `API request failed (${response.status}) for ${path}`,
      response.status
    );
  }

  return response.json() as Promise<T>;
}

export const api = {
  getConstellations: () =>
    getJson<Constellation[]>("/api/constellations"),
  getConstellation: (slug: string) =>
    getJson<Constellation>(`/api/constellations/${slug}`),
  getArchitectureVersions: (slug: string) =>
    getJson<ArchitectureVersion[]>(
      `/api/constellations/${slug}/architecture-versions`
    ),
  getOrbitalShells: (slug: string, versionId: number) =>
    getJson<OrbitalShell[]>(
      `/api/constellations/${slug}/architecture-versions/${versionId}/shells`
    ),
  getOrbitalPlanes: (
    slug: string,
    versionId: number,
    shellId: number
  ) =>
    getJson<OrbitalPlane[]>(
      `/api/constellations/${slug}/architecture-versions/${versionId}/shells/${shellId}/planes`
    ),
  getSatellites: () => getJson<Satellite[]>("/api/satellites"),
  getOrganizations: () =>
    getJson<Organization[]>("/api/organizations"),
  getSources: () => getJson<Source[]>("/api/sources"),
};

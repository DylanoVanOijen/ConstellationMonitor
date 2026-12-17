import type {
  ArchitectureVersion,
  ArchitectureVersionCreate,
  ArchitectureVersionStatusUpdate,
  ArchitectureVersionUpdate,
  Constellation,
  ConstellationCreate,
  ConstellationUpdate,
  ConstellationCategory,
  OrbitalPlane,
  OrbitalPlaneCreate,
  OrbitalPlaneUpdate,
  OrbitalShell,
  OrbitalShellCreate,
  OrbitalShellUpdate,
  Organization,
  Satellite,
  Source,
} from "@/types/api";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly detail?: unknown,
    readonly kind:
      | "http"
      | "network"
      | "response" = "http"
  ) {
    super(message);
    this.name = "ApiError";
  }
}

interface JsonRequestOptions {
  method: "GET" | "POST" | "PATCH";
  body?: unknown;
}

interface ParsedResponseBody {
  parsed: boolean;
  value?: unknown;
  text?: string;
}

async function readJsonResponse(
  response: Response
): Promise<ParsedResponseBody> {
  const text = await response.text();

  if (!text) {
    return { parsed: false };
  }

  try {
    return {
      parsed: true,
      value: JSON.parse(text),
    };
  } catch {
    return {
      parsed: false,
      text,
    };
  }
}

function getFastApiDetail(body: unknown): unknown {
  if (
    typeof body === "object" &&
    body !== null &&
    "detail" in body
  ) {
    return (body as { detail: unknown }).detail;
  }

  return body;
}

function formatDetail(detail: unknown): string | undefined {
  if (typeof detail === "string") {
    return detail;
  }

  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        if (
          typeof item !== "object" ||
          item === null ||
          !("msg" in item)
        ) {
          return undefined;
        }

        const message = (item as { msg: unknown }).msg;
        if (typeof message !== "string") {
          return undefined;
        }

        if (
          "loc" in item &&
          Array.isArray((item as { loc?: unknown }).loc)
        ) {
          const location = (item as { loc: unknown[] }).loc
            .slice(1)
            .join(".");
          return location ? `${location}: ${message}` : message;
        }

        return message;
      })
      .filter((message): message is string => Boolean(message));

    if (messages.length > 0) {
      return messages.join("; ");
    }
  }

  if (detail !== undefined) {
    try {
      return JSON.stringify(detail);
    } catch {
      return undefined;
    }
  }

  return undefined;
}

async function requestJson<T>(
  path: string,
  options: JsonRequestOptions
): Promise<T> {
  const headers = new Headers({
    Accept: "application/json",
  });
  let body: string | undefined;

  if (options.body !== undefined) {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(options.body);
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method: options.method,
      headers,
      body,
      cache: "no-store",
    });
  } catch (error) {
    throw new ApiError(
      `Network request failed for ${path}`,
      0,
      error instanceof Error ? error.message : undefined,
      "network"
    );
  }

  const parsedBody = await readJsonResponse(response);

  if (!response.ok) {
    const detail = parsedBody.parsed
      ? getFastApiDetail(parsedBody.value)
      : parsedBody.text;
    const detailMessage = formatDetail(detail);

    throw new ApiError(
      detailMessage ??
        `API request failed (${response.status}) for ${path}`,
      response.status,
      detail,
      "http"
    );
  }

  if (!parsedBody.parsed) {
    throw new ApiError(
      parsedBody.text
        ? `API returned a non-JSON response for ${path}`
        : `API returned an empty response for ${path}`,
      response.status,
      parsedBody.text,
      "response"
    );
  }

  return parsedBody.value as T;
}

function getJson<T>(path: string): Promise<T> {
  return requestJson<T>(path, { method: "GET" });
}

function postJson<T>(path: string, body: unknown): Promise<T> {
  return requestJson<T>(path, {
    method: "POST",
    body,
  });
}

function patchJson<T>(path: string, body: unknown): Promise<T> {
  return requestJson<T>(path, {
    method: "PATCH",
    body,
  });
}

export const api = {
  getConstellationCategories: () =>
    getJson<ConstellationCategory[]>(
      "/api/constellation-categories"
    ),
  getConstellations: () =>
    getJson<Constellation[]>("/api/constellations"),
  getConstellation: (slug: string) =>
    getJson<Constellation>(`/api/constellations/${slug}`),
  createConstellation: (data: ConstellationCreate) =>
    postJson<Constellation>("/api/constellations", data),
  updateConstellation: (
    slug: string,
    data: ConstellationUpdate
  ) =>
    patchJson<Constellation>(
      `/api/constellations/${slug}`,
      data
    ),
  getArchitectureVersions: (slug: string) =>
    getJson<ArchitectureVersion[]>(
      `/api/constellations/${slug}/architecture-versions`
    ),
  createArchitectureVersion: (
    slug: string,
    data: ArchitectureVersionCreate
  ) =>
    postJson<ArchitectureVersion>(
      `/api/constellations/${slug}/architecture-versions`,
      data
    ),
  updateArchitectureVersion: (
    slug: string,
    versionId: number,
    data: ArchitectureVersionUpdate
  ) =>
    patchJson<ArchitectureVersion>(
      `/api/constellations/${slug}/architecture-versions/${versionId}`,
      data
    ),
  updateArchitectureVersionStatus: (
    slug: string,
    versionId: number,
    data: ArchitectureVersionStatusUpdate
  ) =>
    patchJson<ArchitectureVersion>(
      `/api/constellations/${slug}/architecture-versions/${versionId}/status`,
      data
    ),
  getOrbitalShells: (slug: string, versionId: number) =>
    getJson<OrbitalShell[]>(
      `/api/constellations/${slug}/architecture-versions/${versionId}/shells`
    ),
  createOrbitalShell: (
    slug: string,
    versionId: number,
    data: OrbitalShellCreate
  ) =>
    postJson<OrbitalShell>(
      `/api/constellations/${slug}/architecture-versions/${versionId}/shells`,
      data
    ),
  updateOrbitalShell: (
    slug: string,
    versionId: number,
    shellId: number,
    data: OrbitalShellUpdate
  ) =>
    patchJson<OrbitalShell>(
      `/api/constellations/${slug}/architecture-versions/${versionId}/shells/${shellId}`,
      data
    ),
  getOrbitalPlanes: (
    slug: string,
    versionId: number,
    shellId: number
  ) =>
    getJson<OrbitalPlane[]>(
      `/api/constellations/${slug}/architecture-versions/${versionId}/shells/${shellId}/planes`
    ),
  createOrbitalPlane: (
    slug: string,
    versionId: number,
    shellId: number,
    data: OrbitalPlaneCreate
  ) =>
    postJson<OrbitalPlane>(
      `/api/constellations/${slug}/architecture-versions/${versionId}/shells/${shellId}/planes`,
      data
    ),
  updateOrbitalPlane: (
    slug: string,
    versionId: number,
    shellId: number,
    planeId: number,
    data: OrbitalPlaneUpdate
  ) =>
    patchJson<OrbitalPlane>(
      `/api/constellations/${slug}/architecture-versions/${versionId}/shells/${shellId}/planes/${planeId}`,
      data
    ),
  getSatellites: () => getJson<Satellite[]>("/api/satellites"),
  getOrganizations: () =>
    getJson<Organization[]>("/api/organizations"),
  getSources: () => getJson<Source[]>("/api/sources"),
};

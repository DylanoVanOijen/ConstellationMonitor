import type {
  AdminArchitectureVersion,
  AdminOrbitalPlane,
  AdminOrbitalShell,
  AdminSatelliteAssignment,
  ArchitectureVersionCreate,
  ArchitectureVersionStatusUpdate,
  ArchitectureVersionUpdate,
  Constellation,
  ConstellationCategory,
  ConstellationCreate,
  ConstellationUpdate,
  LoginRequest,
  OrbitalPlaneCreate,
  OrbitalPlaneUpdate,
  OrbitalShellCreate,
  OrbitalShellUpdate,
  Organization,
  PublicArchitectureVersion,
  PublicOrbitalPlane,
  PublicOrbitalShell,
  PublicStats,
  Satellite,
  SatelliteAdminPage,
  SatelliteGeneration,
  SatelliteGenerationCreate,
  SatelliteGenerationUpdate,
  SatellitePageParams,
  SatellitePublicPage,
  SessionInfo,
  Source,
} from "@/types/api";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export const CSRF_HEADER_NAME = "X-CSRF-Token";

/** Read-only admin API; every request needs an admin session. */
export const ADMIN_API_PREFIX = "/api/admin";

export const SESSION_EXPIRED_MESSAGE =
  "Your session has expired or you are not logged in. Please log in again.";

const CSRF_REJECTION_DETAIL = "Invalid CSRF token";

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
  /**
   * Send the HttpOnly session cookie (credentials: "include").
   * Only used for authentication calls, admin reads and mutations;
   * public GET
   * requests are sent exactly as before, without credentials.
   */
  credentialed?: boolean;
  csrfToken?: string;
}

function getApiOrigin(): string {
  const fallbackBase =
    typeof window !== "undefined"
      ? window.location.origin
      : "http://localhost";
  return new URL(API_BASE_URL || "/", fallbackBase).origin;
}

/**
 * Credentials and CSRF tokens may only be sent to the configured API
 * origin. Absolute or protocol-relative paths are rejected so that a
 * caller can never redirect them to another host.
 */
export function assertApiPath(path: string): void {
  if (!path.startsWith("/") || path.startsWith("//") || path.includes("\\")) {
    throw new Error("API paths must be relative to the API base URL");
  }

  const apiOrigin = getApiOrigin();
  const target = new URL(`${API_BASE_URL}${path}`, apiOrigin);
  if (target.origin !== apiOrigin) {
    throw new Error("Refusing to send credentials to another origin");
  }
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

  const init: RequestInit = {
    method: options.method,
    headers,
    body,
    cache: "no-store",
  };

  if (options.credentialed) {
    assertApiPath(path);
    init.credentials = "include";
    if (options.csrfToken) {
      headers.set(CSRF_HEADER_NAME, options.csrfToken);
    }
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, init);
  } catch (error) {
    throw new ApiError(
      `Network request failed for ${path}`,
      0,
      error instanceof Error ? error.message : undefined,
      "network"
    );
  }

  if (response.status === 204) {
    return undefined as T;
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

// --- Cursor pagination (satellites) -------------------------------------------

export const DEFAULT_SATELLITE_PAGE_LIMIT = 50;
export const MAX_SATELLITE_PAGE_LIMIT = 200;

/**
 * Query string for a satellite page. The limit is always sent (50 by
 * default); the cursor only when there is one. The cursor is opaque and
 * passed through URLSearchParams unchanged.
 */
export function satellitePageQuery({
  limit = DEFAULT_SATELLITE_PAGE_LIMIT,
  cursor,
}: SatellitePageParams = {}): string {
  if (
    !Number.isInteger(limit) ||
    limit < 1 ||
    limit > MAX_SATELLITE_PAGE_LIMIT
  ) {
    throw new RangeError(
      `Page limit must be an integer from 1 to ${MAX_SATELLITE_PAGE_LIMIT}`
    );
  }
  const params = new URLSearchParams({ limit: String(limit) });
  if (cursor) {
    params.set("cursor", cursor);
  }
  return params.toString();
}

// --- Session state ----------------------------------------------------------
//
// The session token lives only in the HttpOnly cookie and is never
// readable here. The CSRF token from /api/auth/login or /api/auth/me is
// kept in memory only (not in localStorage or sessionStorage).

let csrfToken: string | null = null;
let sessionRequest: Promise<SessionInfo> | null = null;
const unauthorizedListeners = new Set<() => void>();

/**
 * Subscribe to "an admin read or mutation was rejected with 401". The
 * admin session
 * provider uses this to re-check the session and redirect to login.
 */
export function onUnauthorized(listener: () => void): () => void {
  unauthorizedListeners.add(listener);
  return () => {
    unauthorizedListeners.delete(listener);
  };
}

function notifyUnauthorized(): void {
  for (const listener of [...unauthorizedListeners]) {
    listener();
  }
}

export function clearSessionState(): void {
  csrfToken = null;
}

function rememberSession(session: SessionInfo): SessionInfo {
  csrfToken = session.csrf_token;
  return session;
}

function isApiStatus(error: unknown, status: number): error is ApiError {
  return error instanceof ApiError && error.status === status;
}

function isCsrfRejection(error: unknown): boolean {
  return isApiStatus(error, 403) && error.detail === CSRF_REJECTION_DETAIL;
}

/** GET /api/auth/me. Concurrent calls share one request. */
function getCurrentSession(): Promise<SessionInfo> {
  if (!sessionRequest) {
    sessionRequest = requestJson<SessionInfo>("/api/auth/me", {
      method: "GET",
      credentialed: true,
    })
      .then(rememberSession, (error: unknown) => {
        if (isApiStatus(error, 401)) {
          clearSessionState();
        }
        throw error;
      })
      .finally(() => {
        sessionRequest = null;
      });
  }
  return sessionRequest;
}

async function getCsrfToken(): Promise<string> {
  return csrfToken ?? (await getCurrentSession()).csrf_token;
}

/**
 * Send an authenticated mutation with the session cookie and CSRF
 * token. A CSRF rejection (403) refreshes the token and retries once;
 * the backend rejects such requests before running business logic, so
 * the retry cannot apply a change twice. A 401 clears the local session
 * state and notifies the admin session provider. Other 403 responses
 * (for example missing admin rights) are passed through unchanged.
 */
async function sendMutation<T>(
  method: "POST" | "PATCH",
  path: string,
  body: unknown,
  { notifyOn401 = true }: { notifyOn401?: boolean } = {}
): Promise<T> {
  for (let attempt = 0; ; attempt += 1) {
    try {
      const token = await getCsrfToken();
      return await requestJson<T>(path, {
        method,
        body,
        credentialed: true,
        csrfToken: token,
      });
    } catch (error) {
      if (isApiStatus(error, 401)) {
        clearSessionState();
        if (notifyOn401) {
          notifyUnauthorized();
        }
        throw new ApiError(
          SESSION_EXPIRED_MESSAGE,
          401,
          error.detail,
          "http"
        );
      }
      if (attempt === 0 && isCsrfRejection(error)) {
        clearSessionState();
        continue;
      }
      throw error;
    }
  }
}

/**
 * Admin read (GET /api/admin/...): sends the session cookie, never a
 * CSRF token (reads change nothing). A 401 clears the local session
 * state and notifies the admin session provider, exactly like a
 * mutation; a 403 or any other error is passed through.
 */
async function getAdminJson<T>(path: string): Promise<T> {
  if (!path.startsWith(`${ADMIN_API_PREFIX}/`)) {
    throw new Error("Admin reads must use the /api/admin endpoints");
  }
  try {
    return await requestJson<T>(path, { method: "GET", credentialed: true });
  } catch (error) {
    if (isApiStatus(error, 401)) {
      clearSessionState();
      notifyUnauthorized();
      throw new ApiError(SESSION_EXPIRED_MESSAGE, 401, error.detail, "http");
    }
    throw error;
  }
}

async function login(data: LoginRequest): Promise<SessionInfo> {
  clearSessionState();
  const session = await requestJson<SessionInfo>("/api/auth/login", {
    method: "POST",
    body: data,
    credentialed: true,
  });
  return rememberSession(session);
}

/**
 * POST /api/auth/logout. Resolves when the server-side session is gone,
 * including when it had already expired or been revoked.
 */
async function logout(): Promise<void> {
  try {
    await sendMutation<void>("POST", "/api/auth/logout", undefined, {
      notifyOn401: false,
    });
  } catch (error) {
    if (!isApiStatus(error, 401)) {
      throw error;
    }
    // No valid session any more. Ask the backend to clear the stale
    // cookie; it does not require a CSRF token without a session.
    await requestJson<void>("/api/auth/logout", {
      method: "POST",
      credentialed: true,
    }).catch(() => undefined);
  } finally {
    clearSessionState();
  }
}

function postJson<T>(path: string, body: unknown): Promise<T> {
  return sendMutation<T>("POST", path, body);
}

function patchJson<T>(path: string, body: unknown): Promise<T> {
  return sendMutation<T>("PATCH", path, body);
}

export const api = {
  login,
  logout,
  getCurrentSession,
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
    getJson<PublicArchitectureVersion[]>(
      `/api/constellations/${slug}/architecture-versions`
    ),
  createArchitectureVersion: (
    slug: string,
    data: ArchitectureVersionCreate
  ) =>
    postJson<AdminArchitectureVersion>(
      `/api/constellations/${slug}/architecture-versions`,
      data
    ),
  updateArchitectureVersion: (
    slug: string,
    versionId: number,
    data: ArchitectureVersionUpdate
  ) =>
    patchJson<AdminArchitectureVersion>(
      `/api/constellations/${slug}/architecture-versions/${versionId}`,
      data
    ),
  updateArchitectureVersionStatus: (
    slug: string,
    versionId: number,
    data: ArchitectureVersionStatusUpdate
  ) =>
    patchJson<AdminArchitectureVersion>(
      `/api/constellations/${slug}/architecture-versions/${versionId}/status`,
      data
    ),
  getOrbitalShells: (slug: string, versionId: number) =>
    getJson<PublicOrbitalShell[]>(
      `/api/constellations/${slug}/architecture-versions/${versionId}/shells`
    ),
  createOrbitalShell: (
    slug: string,
    versionId: number,
    data: OrbitalShellCreate
  ) =>
    postJson<AdminOrbitalShell>(
      `/api/constellations/${slug}/architecture-versions/${versionId}/shells`,
      data
    ),
  updateOrbitalShell: (
    slug: string,
    versionId: number,
    shellId: number,
    data: OrbitalShellUpdate
  ) =>
    patchJson<AdminOrbitalShell>(
      `/api/constellations/${slug}/architecture-versions/${versionId}/shells/${shellId}`,
      data
    ),
  getOrbitalPlanes: (
    slug: string,
    versionId: number,
    shellId: number
  ) =>
    getJson<PublicOrbitalPlane[]>(
      `/api/constellations/${slug}/architecture-versions/${versionId}/shells/${shellId}/planes`
    ),
  createOrbitalPlane: (
    slug: string,
    versionId: number,
    shellId: number,
    data: OrbitalPlaneCreate
  ) =>
    postJson<AdminOrbitalPlane>(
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
    patchJson<AdminOrbitalPlane>(
      `/api/constellations/${slug}/architecture-versions/${versionId}/shells/${shellId}/planes/${planeId}`,
      data
    ),
  getSatellites: async (params?: SatellitePageParams) =>
    getJson<SatellitePublicPage>(
      `/api/satellites?${satellitePageQuery(params)}`
    ),
  getSatelliteGenerations: (constellationId?: number) =>
    getJson<SatelliteGeneration[]>(
      constellationId === undefined
        ? "/api/satellite-generations"
        : `/api/satellite-generations?constellation_id=${encodeURIComponent(
            String(constellationId)
          )}`
    ),
  getSatelliteGeneration: (generationId: number) =>
    getJson<SatelliteGeneration>(
      `/api/satellite-generations/${generationId}`
    ),
  createSatelliteGeneration: (data: SatelliteGenerationCreate) =>
    postJson<SatelliteGeneration>("/api/satellite-generations", data),
  updateSatelliteGeneration: (
    generationId: number,
    data: SatelliteGenerationUpdate
  ) =>
    patchJson<SatelliteGeneration>(
      `/api/satellite-generations/${generationId}`,
      data
    ),
  getOrganizations: () =>
    getJson<Organization[]>("/api/organizations"),
  getSources: () => getJson<Source[]>("/api/sources"),
  getStats: () => getJson<PublicStats>("/api/stats"),
};

/**
 * Admin reads (Phase 3.3E.9.2). The admin interface reads only through
 * these functions, never through the public reads in `api`; the public
 * site never uses `adminApi`. Mutations stay in `api` (cookie + CSRF).
 */
export const adminApi = {
  getConstellationCategories: () =>
    getAdminJson<ConstellationCategory[]>(
      `${ADMIN_API_PREFIX}/constellation-categories`
    ),
  getConstellations: () =>
    getAdminJson<Constellation[]>(`${ADMIN_API_PREFIX}/constellations`),
  getConstellation: (slug: string) =>
    getAdminJson<Constellation>(`${ADMIN_API_PREFIX}/constellations/${slug}`),
  getArchitectureVersions: (slug: string) =>
    getAdminJson<AdminArchitectureVersion[]>(
      `${ADMIN_API_PREFIX}/constellations/${slug}/architecture-versions`
    ),
  getArchitectureVersion: (slug: string, versionId: number) =>
    getAdminJson<AdminArchitectureVersion>(
      `${ADMIN_API_PREFIX}/constellations/${slug}/architecture-versions/${versionId}`
    ),
  getOrbitalShells: (slug: string, versionId: number) =>
    getAdminJson<AdminOrbitalShell[]>(
      `${ADMIN_API_PREFIX}/constellations/${slug}/architecture-versions/${versionId}/shells`
    ),
  getOrbitalPlanes: (slug: string, versionId: number, shellId: number) =>
    getAdminJson<AdminOrbitalPlane[]>(
      `${ADMIN_API_PREFIX}/constellations/${slug}/architecture-versions/${versionId}/shells/${shellId}/planes`
    ),
  getSatelliteGenerations: (constellationId?: number) =>
    getAdminJson<SatelliteGeneration[]>(
      constellationId === undefined
        ? `${ADMIN_API_PREFIX}/satellite-generations`
        : `${ADMIN_API_PREFIX}/satellite-generations?constellation_id=${encodeURIComponent(
            String(constellationId)
          )}`
    ),
  getSatelliteGeneration: (generationId: number) =>
    getAdminJson<SatelliteGeneration>(
      `${ADMIN_API_PREFIX}/satellite-generations/${generationId}`
    ),
  getSatellites: async (params?: SatellitePageParams) =>
    getAdminJson<SatelliteAdminPage>(
      `${ADMIN_API_PREFIX}/satellites?${satellitePageQuery(params)}`
    ),
  getSatellite: (satelliteId: number) =>
    getAdminJson<Satellite>(`${ADMIN_API_PREFIX}/satellites/${satelliteId}`),
  getSatelliteAssignments: (satelliteId: number) =>
    getAdminJson<AdminSatelliteAssignment[]>(
      `${ADMIN_API_PREFIX}/satellites/${satelliteId}/assignments`
    ),
  getCurrentSatelliteAssignment: (satelliteId: number) =>
    getAdminJson<AdminSatelliteAssignment>(
      `${ADMIN_API_PREFIX}/satellites/${satelliteId}/assignments/current`
    ),
  getOrganizations: () =>
    getAdminJson<Organization[]>(`${ADMIN_API_PREFIX}/organizations`),
  getOrganization: (organizationId: number) =>
    getAdminJson<Organization>(
      `${ADMIN_API_PREFIX}/organizations/${organizationId}`
    ),
  getSources: () => getAdminJson<Source[]>(`${ADMIN_API_PREFIX}/sources`),
  getSource: (sourceId: number) =>
    getAdminJson<Source>(`${ADMIN_API_PREFIX}/sources/${sourceId}`),
};

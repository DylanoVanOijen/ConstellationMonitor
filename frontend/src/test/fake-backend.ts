import { vi } from "vitest";

/**
 * In-memory stand-in for the FastAPI backend that follows its auth
 * contract (backend/app/auth):
 *
 * - The session cookie is HttpOnly: application code never sees it, and
 *   the "browser" only sends it with credentials: "include".
 * - Unsafe requests need a valid session (401), the admin role (403)
 *   and the session's CSRF token (403 "Invalid CSRF token").
 * - Admin reads (GET /api/admin/...) need a valid session (401) and the
 *   admin role (403), but no CSRF token. They serve every record; the
 *   public GET endpoints follow the visibility policy of
 *   backend/app/visibility.py (Phase 3.3E.9.4): draft architecture
 *   versions, their shells and planes are hidden behind the same 404 as
 *   a missing record, and internal notes are never public.
 * - Logout without a valid session returns 204 and clears the cookie.
 */

export const API_ORIGIN = "http://localhost:8000";
export const ADMIN_EMAIL = "admin@example.com";
export const ADMIN_PASSWORD = "correct horse battery staple";

export interface RecordedCall {
  url: string;
  method: string;
  path: string;
  headers: Headers;
  credentials: RequestCredentials | undefined;
  /** The fetch cache mode the client asked for. */
  cache: RequestCache | undefined;
  body: unknown;
}

interface FakeSession {
  csrfToken: string;
  role: string;
  valid: boolean;
}

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

export class FakeBackend {
  readonly calls: RecordedCall[] = [];
  readonly sessions = new Map<string, FakeSession>();
  /** The browser's HttpOnly cookie for the API origin. */
  cookie: string | null = null;
  networkDown = false;
  /** Test hook, called for every request before it is handled. */
  beforeHandle: ((call: RecordedCall) => void) | null = null;
  role = "admin";
  categories = [{ id: 1, name: "Communication", slug: "communication" }];
  constellations: Array<Record<string, unknown>> = [];
  /** Admin-shaped architecture versions per constellation slug. */
  architectureVersions = new Map<string, Array<Record<string, unknown>>>();
  /** Admin-shaped shells per architecture version id. */
  shells = new Map<number, Array<Record<string, unknown>>>();
  /** Admin-shaped planes per shell id. */
  planes = new Map<number, Array<Record<string, unknown>>>();
  /**
   * Satellites, served as cursor pages by GET /api/satellites and
   * GET /api/admin/satellites (backend/app/pagination.py). Kept sorted
   * by id, like the backend.
   */
  satellites: Array<Record<string, unknown> & { id: number }> = [];
  /** Test hook: fail the next satellite page requests with this status. */
  failSatellitePages: number[] = [];
  /** Counts beyond the constellations list, for GET /api/stats. */
  counts = { satellites: 0, organizations: 0, sources: 0 };
  private counter = 0;

  readonly fetch = vi.fn(
    async (input: RequestInfo | URL, init: RequestInit = {}) =>
      this.handle(String(input), init)
  );

  install(): this {
    vi.stubGlobal("fetch", this.fetch);
    return this;
  }

  /** Server-side: invalidate every session (expiry or revocation). */
  expireAllSessions(): void {
    for (const session of this.sessions.values()) {
      session.valid = false;
    }
  }

  csrfCalls(): RecordedCall[] {
    return this.calls.filter((call) => call.headers.has("X-CSRF-Token"));
  }

  callsTo(method: string, path: string): RecordedCall[] {
    return this.calls.filter(
      (call) => call.method === method && call.path === path
    );
  }

  private currentSession(call: RecordedCall): FakeSession | null {
    if (call.credentials !== "include" || this.cookie === null) {
      return null;
    }
    const session = this.sessions.get(this.cookie);
    return session && session.valid ? session : null;
  }

  private sessionBody(session: FakeSession) {
    return {
      user: { id: 1, email: ADMIN_EMAIL, role: session.role },
      csrf_token: session.csrfToken,
      expires_at: "2026-12-21T09:00:00Z",
      idle_expires_at: "2026-12-20T21:30:00Z",
    };
  }

  private async handle(url: string, init: RequestInit): Promise<Response> {
    const parsed = new URL(url);
    const call: RecordedCall = {
      url,
      method: (init.method ?? "GET").toUpperCase(),
      path: parsed.pathname,
      headers: new Headers(init.headers),
      credentials: init.credentials,
      cache: init.cache,
      body: typeof init.body === "string" ? JSON.parse(init.body) : undefined,
    };
    this.calls.push(call);
    this.beforeHandle?.(call);

    if (this.networkDown) {
      throw new TypeError("Failed to fetch");
    }
    if (parsed.origin !== API_ORIGIN) {
      throw new Error(`Request to unexpected origin: ${parsed.origin}`);
    }

    const session = this.currentSession(call);
    const key = `${call.method} ${call.path}`;

    if (key === "POST /api/auth/login") {
      const body = call.body as { email: string; password: string };
      if (body.email !== ADMIN_EMAIL || body.password !== ADMIN_PASSWORD) {
        return json(401, { detail: "Invalid email or password" });
      }
      this.counter += 1;
      const token = `session-${this.counter}`;
      const created: FakeSession = {
        csrfToken: `csrf-${this.counter}`,
        role: this.role,
        valid: true,
      };
      this.sessions.set(token, created);
      if (call.credentials === "include") {
        this.cookie = token;
      }
      return json(200, this.sessionBody(created));
    }

    if (key === "GET /api/auth/me") {
      return session
        ? json(200, this.sessionBody(session))
        : json(401, { detail: "Not authenticated" });
    }

    if (key === "POST /api/auth/logout") {
      if (session) {
        if (call.headers.get("X-CSRF-Token") !== session.csrfToken) {
          return json(403, { detail: "Invalid CSRF token" });
        }
        session.valid = false;
      }
      this.cookie = null;
      return new Response(null, { status: 204 });
    }

    if (call.method === "GET" && call.path.startsWith("/api/admin/")) {
      if (!session) {
        return json(401, { detail: "Not authenticated" });
      }
      if (session.role !== "admin") {
        return json(403, { detail: "Admin privileges required" });
      }
      return this.readGet(
        "/api/" + call.path.slice("/api/admin/".length),
        "admin",
        new URL(call.url).searchParams
      );
    }

    if (call.method === "GET") {
      return this.readGet(
        call.path,
        "public",
        new URL(call.url).searchParams
      );
    }

    return this.mutate(call, session, key);
  }

  /** Data of the public GET endpoints and their /api/admin twins. */
  private readGet(
    path: string,
    scope: "public" | "admin",
    query: URLSearchParams
  ): Response {
    if (path === "/api/constellation-categories") {
      return json(200, this.categories);
    }
    if (path === "/api/constellations") {
      return json(200, this.constellations);
    }
    if (path === "/api/satellites") {
      return this.satellitePage(query);
    }
    if (path === "/api/stats") {
      // Public only, like the backend: there is no /api/admin/stats.
      if (scope === "admin") {
        return json(404, { detail: "Not Found" });
      }
      return json(200, {
        constellations: this.constellations.length,
        ...this.counts,
      });
    }
    if (
      ["/api/organizations", "/api/sources"].includes(path)
    ) {
      return json(200, []);
    }
    const nested = path.match(
      /^\/api\/constellations\/([^/]+)\/architecture-versions\/(\d+)(\/shells(?:\/(\d+)\/planes)?)?$/
    );
    if (nested) {
      return this.readVersionPath(
        nested[1],
        Number(nested[2]),
        nested[3],
        nested[4] === undefined ? null : Number(nested[4]),
        scope
      );
    }
    const detail = path.match(
      /^\/api\/constellations\/([^/]+)(\/architecture-versions)?$/
    );
    if (detail) {
      const found = this.constellations.find(
        (item) => item.slug === detail[1]
      );
      if (!found) {
        return json(404, { detail: "Constellation not found" });
      }
      if (!detail[2]) {
        return json(200, found);
      }
      return json(200, this.visibleVersions(detail[1], scope).map(
        (version) => this.shape(version, scope)
      ));
    }
    return json(404, { detail: "Not found" });
  }

  /**
   * Mirrors the backend keyset pagination: limit 1..200 (default 50),
   * an opaque cursor (here the same base64url "v1:<id>" encoding), at
   * most `limit` items after the cursor id, next_cursor null on the last
   * page. Invalid input gives 422. Satellites are public as well as
   * admin data, so both scopes list the same records.
   */
  private satellitePage(query: URLSearchParams): Response {
    const failure = this.failSatellitePages.shift();
    if (failure !== undefined) {
      return json(failure, { detail: "Satellite page failed" });
    }

    const rawLimit = query.get("limit") ?? "50";
    const limit = /^[0-9]+$/.test(rawLimit) ? Number(rawLimit) : NaN;
    if (!(limit >= 1 && limit <= 200)) {
      return json(422, {
        detail: [{ type: "value_error", loc: ["query", "limit"], msg: "Invalid limit" }],
      });
    }

    let afterId = 0;
    const cursor = query.get("cursor");
    if (cursor !== null) {
      const decoded = decodeFakeCursor(cursor);
      if (decoded === null) {
        return json(422, {
          detail: [{ type: "value_error", loc: ["query", "cursor"], msg: "Invalid cursor" }],
        });
      }
      afterId = decoded;
    }

    const rows = [...this.satellites]
      .sort((a, b) => a.id - b.id)
      .filter((satellite) => satellite.id > afterId)
      .slice(0, limit + 1);
    const items = rows.slice(0, limit);
    return json(200, {
      items,
      next_cursor:
        rows.length > limit ? encodeFakeCursor(items[items.length - 1].id) : null,
    });
  }

  /** Mirrors app.visibility: only drafts are hidden from the public. */
  private visibleVersions(slug: string, scope: "public" | "admin") {
    const versions = this.architectureVersions.get(slug) ?? [];
    return scope === "admin"
      ? versions
      : versions.filter((version) => version.status !== "draft");
  }

  private shape(record: Record<string, unknown>, scope: "public" | "admin") {
    if (scope === "admin") {
      return record;
    }
    const { notes: _notes, ...publicRecord } = record;
    void _notes;
    return publicRecord;
  }

  private readVersionPath(
    slug: string,
    versionId: number,
    shellsPath: string | undefined,
    shellId: number | null,
    scope: "public" | "admin"
  ): Response {
    const version = this.visibleVersions(slug, scope).find(
      (item) => item.id === versionId
    );
    if (shellId !== null) {
      const shell = version
        ? (this.shells.get(versionId) ?? []).find((item) => item.id === shellId)
        : undefined;
      if (!shell) {
        return json(404, { detail: "Orbital shell not found" });
      }
      return json(200, (this.planes.get(shellId) ?? []).map(
        (plane) => this.shape(plane, scope)
      ));
    }
    if (!version) {
      if (!shellsPath && !this.constellations.some((c) => c.slug === slug)) {
        return json(404, { detail: "Constellation not found" });
      }
      return json(404, { detail: "Architecture version not found" });
    }
    if (shellsPath) {
      return json(200, (this.shells.get(versionId) ?? []).map(
        (shell) => this.shape(shell, scope)
      ));
    }
    return json(200, this.shape(version, scope));
  }

  private mutate(
    call: RecordedCall,
    session: FakeSession | null,
    key: string
  ): Response {
    // Every other (unsafe) request: require_admin_mutation.
    if (!session) {
      return json(401, { detail: "Not authenticated" });
    }
    if (session.role !== "admin") {
      return json(403, { detail: "Admin privileges required" });
    }
    if (call.headers.get("X-CSRF-Token") !== session.csrfToken) {
      return json(403, { detail: "Invalid CSRF token" });
    }

    if (key === "POST /api/constellations") {
      const body = call.body as { name: string; category_id: number };
      const created = {
        id: this.constellations.length + 1,
        name: body.name,
        slug: body.name.toLowerCase().replace(/[^a-z0-9]+/g, "-"),
        operator: null,
        description: null,
        website: null,
        category: this.categories[0],
      };
      this.constellations.push(created);
      return json(201, created);
    }

    return json(404, { detail: "Not found" });
  }
}

export function encodeFakeCursor(id: number): string {
  return btoa(`v1:${id}`).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function decodeFakeCursor(cursor: string): number | null {
  if (!/^[A-Za-z0-9_-]{1,32}$/.test(cursor)) {
    return null;
  }
  try {
    const payload = atob(cursor.replace(/-/g, "+").replace(/_/g, "/"));
    const match = /^v1:([1-9][0-9]*)$/.exec(payload);
    return match && encodeFakeCursor(Number(match[1])) === cursor
      ? Number(match[1])
      : null;
  } catch {
    return null;
  }
}

/** A realistic catalog of `count` satellites with sparse, ascending ids. */
export function makeSatellites(count: number, firstId = 1, step = 3) {
  return Array.from({ length: count }, (_, index) => {
    const id = firstId + index * step;
    return {
      id,
      norad_catalog_id: 40000 + id,
      name: `SAT-${String(id).padStart(4, "0")}`,
      international_designator: `2020-${String(index + 1).padStart(3, "0")}A`,
      object_type: "payload",
      launch_date: "2020-01-01T00:00:00",
      decay_date: null,
      generation_id: null,
      generation: null,
    };
  });
}

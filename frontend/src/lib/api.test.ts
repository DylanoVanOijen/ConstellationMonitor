import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  ADMIN_EMAIL,
  ADMIN_PASSWORD,
  API_ORIGIN,
  FakeBackend,
} from "@/test/fake-backend";

import {
  ApiError,
  SESSION_EXPIRED_MESSAGE,
  api,
  assertApiPath,
  onUnauthorized,
} from "./api";

const CREATE = { name: "New Constellation", category_id: 1 };

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

let backend: FakeBackend;

beforeEach(() => {
  backend = new FakeBackend().install();
});

async function loginAsAdmin(): Promise<void> {
  await api.login({ email: ADMIN_EMAIL, password: ADMIN_PASSWORD });
}

describe("public requests", () => {
  it("sends public GET requests without credentials or CSRF header", async () => {
    await loginAsAdmin();

    await api.getConstellations();

    const [call] = backend.callsTo("GET", "/api/constellations");
    expect(call.credentials).toBeUndefined();
    expect(call.headers.has("X-CSRF-Token")).toBe(false);
  });

  it("public GET requests work without a session", async () => {
    await expect(api.getConstellations()).resolves.toEqual([]);
    expect(backend.callsTo("GET", "/api/auth/me")).toHaveLength(0);
  });
});

describe("login", () => {
  it("logs in with credentials and stores the CSRF token in memory", async () => {
    const storageWrites = vi.spyOn(window.Storage.prototype, "setItem");

    const session = await api.login({
      email: ADMIN_EMAIL,
      password: ADMIN_PASSWORD,
    });

    expect(session.user).toEqual({ id: 1, email: ADMIN_EMAIL, role: "admin" });
    const [call] = backend.callsTo("POST", "/api/auth/login");
    expect(call.credentials).toBe("include");
    expect(call.headers.has("X-CSRF-Token")).toBe(false);
    expect(call.url).toBe(`${API_ORIGIN}/api/auth/login`);
    expect(call.url).not.toContain(ADMIN_PASSWORD);
    expect(storageWrites).not.toHaveBeenCalled();
    expect(document.cookie).toBe("");
  });

  it("rejects invalid credentials without notifying session listeners", async () => {
    const listener = vi.fn();
    onUnauthorized(listener);

    const error = await api
      .login({ email: ADMIN_EMAIL, password: "wrong password!!" })
      .catch((e: unknown) => e);

    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(401);
    expect((error as ApiError).message).not.toContain("wrong password!!");
    expect(listener).not.toHaveBeenCalled();
  });

  it("never logs credentials", async () => {
    const spies = (["log", "info", "warn", "error", "debug"] as const).map(
      (method) => vi.spyOn(console, method).mockImplementation(() => {})
    );

    await api
      .login({ email: ADMIN_EMAIL, password: "wrong password!!" })
      .catch(() => undefined);
    await loginAsAdmin();
    await api.createConstellation(CREATE);

    for (const spy of spies) {
      expect(spy).not.toHaveBeenCalled();
    }
  });
});

describe("session check", () => {
  it("returns the session from /api/auth/me with credentials", async () => {
    await loginAsAdmin();

    const session = await api.getCurrentSession();

    expect(session.csrf_token).toBe("csrf-1");
    const [call] = backend.callsTo("GET", "/api/auth/me");
    expect(call.credentials).toBe("include");
  });

  it("reports an expired session as 401", async () => {
    await loginAsAdmin();
    backend.expireAllSessions();

    await expect(api.getCurrentSession()).rejects.toMatchObject({
      status: 401,
    });
  });

  it("reports network failures as network errors, not as 401", async () => {
    backend.networkDown = true;

    await expect(api.getCurrentSession()).rejects.toMatchObject({
      kind: "network",
      status: 0,
    });
  });

  it("shares one request between concurrent session checks", async () => {
    await loginAsAdmin();

    await Promise.all([api.getCurrentSession(), api.getCurrentSession()]);

    expect(backend.callsTo("GET", "/api/auth/me")).toHaveLength(1);
  });
});

describe("mutations", () => {
  it("sends the session cookie and the CSRF token from login", async () => {
    await loginAsAdmin();

    await api.createConstellation(CREATE);

    const [call] = backend.callsTo("POST", "/api/constellations");
    expect(call.credentials).toBe("include");
    expect(call.headers.get("X-CSRF-Token")).toBe("csrf-1");
    expect(backend.callsTo("GET", "/api/auth/me")).toHaveLength(0);
  });

  it("fetches the CSRF token from /api/auth/me when it is not in memory", async () => {
    await loginAsAdmin();
    const { clearSessionState } = await import("./api");
    clearSessionState(); // e.g. after a full page reload

    await api.createConstellation(CREATE);

    expect(backend.callsTo("GET", "/api/auth/me")).toHaveLength(1);
    const [call] = backend.callsTo("POST", "/api/constellations");
    expect(call.headers.get("X-CSRF-Token")).toBe("csrf-1");
  });

  it("only ever sends CSRF tokens to the API origin", async () => {
    await loginAsAdmin();
    await api.createConstellation(CREATE);
    await api.logout();

    expect(backend.csrfCalls().length).toBeGreaterThan(0);
    for (const call of backend.csrfCalls()) {
      expect(new URL(call.url).origin).toBe(API_ORIGIN);
    }
  });

  it("turns 401 into a session-expired error and notifies listeners", async () => {
    const listener = vi.fn();
    onUnauthorized(listener);
    await loginAsAdmin();
    backend.expireAllSessions();

    const error = await api.createConstellation(CREATE).catch((e) => e);

    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(401);
    expect(error.message).toBe(SESSION_EXPIRED_MESSAGE);
    expect(listener).toHaveBeenCalledTimes(1);
    expect(backend.callsTo("POST", "/api/constellations")).toHaveLength(1);
  });

  it("treats 401 from the CSRF lookup as an expired session", async () => {
    const listener = vi.fn();
    onUnauthorized(listener);

    await expect(api.createConstellation(CREATE)).rejects.toMatchObject({
      status: 401,
      message: SESSION_EXPIRED_MESSAGE,
    });
    expect(listener).toHaveBeenCalledTimes(1);
    expect(backend.callsTo("POST", "/api/constellations")).toHaveLength(0);
  });

  it("does not treat 403 for missing admin rights as an expired session", async () => {
    const listener = vi.fn();
    onUnauthorized(listener);
    backend.role = "editor";
    await loginAsAdmin();

    await expect(api.createConstellation(CREATE)).rejects.toMatchObject({
      status: 403,
      message: "Admin privileges required",
    });
    expect(listener).not.toHaveBeenCalled();
    expect(backend.callsTo("POST", "/api/constellations")).toHaveLength(1);
    expect(backend.callsTo("GET", "/api/auth/me")).toHaveLength(0);
  });

  it("refreshes a rejected CSRF token once and retries", async () => {
    const listener = vi.fn();
    onUnauthorized(listener);
    await loginAsAdmin();
    // Another tab logged in again: the in-memory token is now stale.
    await api.login({ email: ADMIN_EMAIL, password: ADMIN_PASSWORD });
    const { clearSessionState } = await import("./api");
    clearSessionState();
    backend.sessions.get("session-2")!.csrfToken = "csrf-rotated";
    // Give the client a stale token via a session response.
    const fetchSpy = backend.fetch;
    fetchSpy.mockImplementationOnce(async () =>
      jsonResponse(200, {
        user: { id: 1, email: ADMIN_EMAIL, role: "admin" },
        csrf_token: "csrf-stale",
        expires_at: "2026-12-21T09:00:00Z",
        idle_expires_at: "2026-12-20T21:30:00Z",
      })
    );
    await api.getCurrentSession();

    await api.createConstellation(CREATE);

    const posts = backend.callsTo("POST", "/api/constellations");
    expect(posts.map((call) => call.headers.get("X-CSRF-Token"))).toEqual([
      "csrf-stale",
      "csrf-rotated",
    ]);
    expect(listener).not.toHaveBeenCalled();
  });

  it("does not loop when the CSRF token keeps being rejected", async () => {
    await loginAsAdmin();
    backend.fetch.mockImplementation(async (input: RequestInfo | URL) =>
      String(input).endsWith("/api/auth/me")
        ? jsonResponse(200, {
            user: { id: 1, email: ADMIN_EMAIL, role: "admin" },
            csrf_token: "still-wrong",
            expires_at: "2026-12-21T09:00:00Z",
            idle_expires_at: "2026-12-20T21:30:00Z",
          })
        : jsonResponse(403, { detail: "Invalid CSRF token" })
    );

    await expect(api.createConstellation(CREATE)).rejects.toMatchObject({
      status: 403,
      message: "Invalid CSRF token",
    });
    // Original attempt + one retry, with one token refresh in between.
    expect(backend.fetch).toHaveBeenCalledTimes(1 + 3);
  });

  it("keeps existing validation error formatting", async () => {
    await loginAsAdmin();
    backend.fetch.mockImplementationOnce(async () =>
      jsonResponse(422, {
        detail: [
          {
            type: "string_too_short",
            loc: ["body", "name"],
            msg: "String should have at least 1 character",
          },
        ],
      })
    );

    await expect(api.createConstellation(CREATE)).rejects.toMatchObject({
      status: 422,
      message: "name: String should have at least 1 character",
    });
  });
});

describe("logout", () => {
  it("revokes the session with cookie and CSRF token", async () => {
    await loginAsAdmin();

    await api.logout();

    const [call] = backend.callsTo("POST", "/api/auth/logout");
    expect(call.credentials).toBe("include");
    expect(call.headers.get("X-CSRF-Token")).toBe("csrf-1");
    expect(backend.cookie).toBeNull();
    await expect(api.getCurrentSession()).rejects.toMatchObject({
      status: 401,
    });
  });

  it("succeeds quietly when the session already expired", async () => {
    const listener = vi.fn();
    onUnauthorized(listener);
    await loginAsAdmin();
    const { clearSessionState } = await import("./api");
    clearSessionState();
    backend.expireAllSessions();

    await expect(api.logout()).resolves.toBeUndefined();

    expect(listener).not.toHaveBeenCalled();
    expect(backend.cookie).toBeNull();
  });

  it("reports network failures instead of pretending to log out", async () => {
    await loginAsAdmin();
    backend.networkDown = true;

    await expect(api.logout()).rejects.toMatchObject({ kind: "network" });
  });
});

describe("assertApiPath", () => {
  it.each([
    "https://evil.example.com/api/constellations",
    "//evil.example.com/api/constellations",
    "/\\evil.example.com",
    "api/constellations",
  ])("rejects non-API destination %s", (path) => {
    expect(() => assertApiPath(path)).toThrow();
  });

  it("accepts relative API paths", () => {
    expect(() => assertApiPath("/api/constellations")).not.toThrow();
  });
});

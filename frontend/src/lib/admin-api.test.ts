/**
 * Admin reads (Phase 3.3E.9.2): every admin read goes to /api/admin with
 * the session cookie and without a CSRF token; public reads stay
 * anonymous and never touch /api/admin.
 */
import { beforeEach, describe, expect, it } from "vitest";

import { ADMIN_EMAIL, ADMIN_PASSWORD, FakeBackend } from "@/test/fake-backend";

import {
  ADMIN_API_PREFIX,
  ApiError,
  SESSION_EXPIRED_MESSAGE,
  adminApi,
  api,
  onUnauthorized,
} from "./api";

type AdminRead = keyof typeof adminApi;

const VERSION = "/api/admin/constellations/starlink/architecture-versions";

/** Every admin read, called with sample arguments, and its exact path. */
const ADMIN_READS: Record<AdminRead, [() => Promise<unknown>, string]> = {
  getConstellationCategories: [
    () => adminApi.getConstellationCategories(),
    "/api/admin/constellation-categories",
  ],
  getConstellations: [
    () => adminApi.getConstellations(),
    "/api/admin/constellations",
  ],
  getConstellation: [
    () => adminApi.getConstellation("starlink"),
    "/api/admin/constellations/starlink",
  ],
  getArchitectureVersions: [
    () => adminApi.getArchitectureVersions("starlink"),
    VERSION,
  ],
  getArchitectureVersion: [
    () => adminApi.getArchitectureVersion("starlink", 3),
    `${VERSION}/3`,
  ],
  getOrbitalShells: [
    () => adminApi.getOrbitalShells("starlink", 3),
    `${VERSION}/3/shells`,
  ],
  getOrbitalPlanes: [
    () => adminApi.getOrbitalPlanes("starlink", 3, 5),
    `${VERSION}/3/shells/5/planes`,
  ],
  getSatelliteGenerations: [
    () => adminApi.getSatelliteGenerations(2),
    "/api/admin/satellite-generations",
  ],
  getSatelliteGeneration: [
    () => adminApi.getSatelliteGeneration(7),
    "/api/admin/satellite-generations/7",
  ],
  getSatellites: [() => adminApi.getSatellites(), "/api/admin/satellites"],
  getSatellite: [() => adminApi.getSatellite(4), "/api/admin/satellites/4"],
  getSatelliteAssignments: [
    () => adminApi.getSatelliteAssignments(4),
    "/api/admin/satellites/4/assignments",
  ],
  getCurrentSatelliteAssignment: [
    () => adminApi.getCurrentSatelliteAssignment(4),
    "/api/admin/satellites/4/assignments/current",
  ],
  getOrganizations: [
    () => adminApi.getOrganizations(),
    "/api/admin/organizations",
  ],
  getOrganization: [
    () => adminApi.getOrganization(6),
    "/api/admin/organizations/6",
  ],
  getSources: [() => adminApi.getSources(), "/api/admin/sources"],
  getSource: [() => adminApi.getSource(8), "/api/admin/sources/8"],
};

let backend: FakeBackend;

beforeEach(() => {
  backend = new FakeBackend().install();
});

async function loginAsAdmin(): Promise<void> {
  await api.login({ email: ADMIN_EMAIL, password: ADMIN_PASSWORD });
  backend.calls.length = 0;
}

describe("adminApi", () => {
  it("covers every admin read function", () => {
    expect(Object.keys(adminApi).sort()).toEqual(
      Object.keys(ADMIN_READS).sort()
    );
  });

  it.each(Object.entries(ADMIN_READS))(
    "%s reads /api/admin with the session cookie and no CSRF token",
    async (_name, [read, path]) => {
      await loginAsAdmin();

      await read().catch(() => undefined);

      expect(backend.calls).toHaveLength(1);
      const [call] = backend.calls;
      expect(call.method).toBe("GET");
      expect(call.path).toBe(path);
      expect(call.path.startsWith(`${ADMIN_API_PREFIX}/`)).toBe(true);
      expect(call.credentials).toBe("include");
      expect(call.headers.has("X-CSRF-Token")).toBe(false);
      expect(new URL(call.url).origin).toBe("http://localhost:8000");
    }
  );

  it("passes the constellation filter as a query parameter", async () => {
    await loginAsAdmin();

    await adminApi.getSatelliteGenerations(2).catch(() => undefined);

    expect(backend.calls[0].url).toBe(
      "http://localhost:8000/api/admin/satellite-generations?constellation_id=2"
    );
  });

  it("returns admin data for a signed-in admin", async () => {
    backend.constellations.push({ id: 1, slug: "starlink", name: "Starlink" });
    await loginAsAdmin();

    await expect(adminApi.getConstellations()).resolves.toEqual([
      { id: 1, slug: "starlink", name: "Starlink" },
    ]);
  });

  it("turns 401 into a session-expired error and notifies listeners once", async () => {
    let notified = 0;
    const unsubscribe = onUnauthorized(() => {
      notified += 1;
    });

    const error = await adminApi.getConstellations().catch((e: unknown) => e);

    unsubscribe();
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(401);
    expect((error as ApiError).message).toBe(SESSION_EXPIRED_MESSAGE);
    expect(notified).toBe(1);
    expect(backend.calls).toHaveLength(1);
  });

  it("passes 403 for missing admin rights through unchanged", async () => {
    backend.role = "viewer";
    await loginAsAdmin();
    let notified = 0;
    const unsubscribe = onUnauthorized(() => {
      notified += 1;
    });

    const error = await adminApi.getConstellations().catch((e: unknown) => e);

    unsubscribe();
    expect((error as ApiError).status).toBe(403);
    expect((error as ApiError).message).toBe("Admin privileges required");
    expect(notified).toBe(0);
  });
});

describe("public reads stay public", () => {
  it.each([
    ["getConstellations", () => api.getConstellations()],
    ["getConstellation", () => api.getConstellation("starlink")],
    ["getArchitectureVersions", () => api.getArchitectureVersions("starlink")],
    ["getOrbitalShells", () => api.getOrbitalShells("starlink", 3)],
    ["getOrbitalPlanes", () => api.getOrbitalPlanes("starlink", 3, 5)],
    ["getSatellites", () => api.getSatellites()],
    ["getOrganizations", () => api.getOrganizations()],
    ["getSources", () => api.getSources()],
  ])("%s uses the public endpoint without credentials", async (_name, read) => {
    await loginAsAdmin();

    await read().catch(() => undefined);

    const [call] = backend.calls;
    expect(call.path.startsWith("/api/admin")).toBe(false);
    expect(call.credentials).toBeUndefined();
    expect(call.headers.has("X-CSRF-Token")).toBe(false);
  });
});

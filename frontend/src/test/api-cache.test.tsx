/**
 * API cache behaviour (Phase 3.3E.9.5).
 *
 * The backend answers every API request with Cache-Control: no-store.
 * The frontend asks for the same explicitly: every API request goes
 * through the central client (src/lib/api.ts) with cache: "no-store",
 * so neither the browser HTTP cache nor Next.js fetch caching can serve
 * a stale API response. Credentials and CSRF behaviour are unchanged.
 */
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";

import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import Home from "@/app/page";
import ConstellationDetail from "@/app/constellations/[slug]/constellation-detail";
import { adminApi, api } from "@/lib/api";

import { ADMIN_EMAIL, ADMIN_PASSWORD, FakeBackend } from "./fake-backend";
import { navigateTo } from "./navigation";

const SRC = join(__dirname, "..");

let backend: FakeBackend;

beforeEach(() => {
  backend = new FakeBackend().install();
  backend.constellations.push({
    id: 1,
    name: "Cache Constellation",
    slug: "cache-constellation",
    operator: null,
    description: null,
    website: null,
    category: { id: 1, name: "Communication", slug: "communication" },
  });
});

function sourceFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) {
      return name === "test" ? [] : sourceFiles(path);
    }
    return /\.(ts|tsx)$/.test(name) && !/\.test\.tsx?$/.test(name)
      ? [path]
      : [];
  });
}

describe("central API client cache mode", () => {
  it("public reads use no-store, without credentials or CSRF", async () => {
    await api.getConstellations();
    await api.getConstellation("cache-constellation");
    await api.getArchitectureVersions("cache-constellation");

    expect(backend.calls).toHaveLength(3);
    for (const call of backend.calls) {
      expect(call.cache).toBe("no-store");
      expect(call.credentials).toBeUndefined();
      expect(call.headers.has("X-CSRF-Token")).toBe(false);
    }
  });

  it("login, /me, admin reads, mutations and logout use no-store", async () => {
    await api.login({ email: ADMIN_EMAIL, password: ADMIN_PASSWORD });
    await api.getCurrentSession();
    await adminApi.getConstellations();
    await api.createConstellation({ name: "Cached Not", category_id: 1 });
    await api.logout();

    const byKey = new Map(
      backend.calls.map((call) => [`${call.method} ${call.path}`, call])
    );
    expect([...byKey.keys()]).toEqual(
      expect.arrayContaining([
        "POST /api/auth/login",
        "GET /api/auth/me",
        "GET /api/admin/constellations",
        "POST /api/constellations",
        "POST /api/auth/logout",
      ])
    );
    for (const call of backend.calls) {
      expect(call.cache, `${call.method} ${call.path}`).toBe("no-store");
      expect(call.credentials).toBe("include");
    }

    // Existing CSRF behaviour: only mutations and logout carry the token.
    expect(
      byKey.get("GET /api/admin/constellations")!.headers.has("X-CSRF-Token")
    ).toBe(false);
    expect(
      byKey.get("POST /api/constellations")!.headers.get("X-CSRF-Token")
    ).toBeTruthy();
    expect(
      byKey.get("POST /api/auth/logout")!.headers.get("X-CSRF-Token")
    ).toBeTruthy();
  });

  it("a repeated public read returns fresh data", async () => {
    expect(await api.getConstellations()).toHaveLength(1);

    backend.constellations.pop();

    expect(await api.getConstellations()).toEqual([]);
    expect(backend.calls).toHaveLength(2);
  });
});

describe("public pages", () => {
  it("load their data with no-store only", async () => {
    navigateTo("/");
    const home = render(<Home />);
    expect(await screen.findByText("Cache Constellation")).toBeInTheDocument();
    home.unmount();

    navigateTo("/constellations/cache-constellation");
    render(<ConstellationDetail slug="cache-constellation" />);
    expect(
      await screen.findByText("No architecture versions available.")
    ).toBeInTheDocument();

    expect(backend.calls.length).toBeGreaterThanOrEqual(3);
    for (const call of backend.calls) {
      expect(call.cache).toBe("no-store");
      expect(call.path.startsWith("/api/admin")).toBe(false);
    }
  });
});

describe("no other cache path exists in the source", () => {
  const files = sourceFiles(SRC);
  const sources = new Map(
    files.map((file) => [relative(SRC, file), readFileSync(file, "utf8")])
  );

  it("only the central API client calls fetch", () => {
    const callers = [...sources]
      .filter(([, source]) => /\bfetch\(/.test(source))
      .map(([file]) => file);

    expect(callers).toEqual(["lib/api.ts"]);
  });

  it("the client sets no-store on the request it sends", () => {
    const client = sources.get("lib/api.ts")!;

    expect(client.match(/\bfetch\(/g)).toHaveLength(1);
    expect(client.match(/cache: "no-store"/g)).toHaveLength(1);
  });

  it("nothing opts into Next.js data caching", () => {
    for (const [file, source] of sources) {
      expect(source, file).not.toMatch(/force-cache|only-if-cached/);
      expect(source, file).not.toMatch(/\brevalidate\s*[:=]/);
      expect(source, file).not.toMatch(/["']use cache["']/);
      expect(source, file).not.toMatch(/unstable_cache|cacheLife|cacheTag/);
    }
  });
});

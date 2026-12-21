/**
 * Cursor-paginated satellite reads (Phase 3.3E.9.7.2).
 *
 * api.getSatellites() and adminApi.getSatellites() return the page
 * envelope { items, next_cursor } of backend/app/pagination.py. The
 * limit is always sent (50 by default), the opaque cursor only when
 * there is one. Public reads stay anonymous; admin reads keep the
 * session cookie and the 401/403 handling. No CSRF token, no-store.
 */
import { beforeEach, describe, expect, it } from "vitest";

import {
  ADMIN_EMAIL,
  ADMIN_PASSWORD,
  FakeBackend,
  encodeFakeCursor,
  makeSatellites,
} from "@/test/fake-backend";

import {
  ApiError,
  DEFAULT_SATELLITE_PAGE_LIMIT,
  SESSION_EXPIRED_MESSAGE,
  adminApi,
  api,
  onUnauthorized,
  satellitePageQuery,
} from "./api";

let backend: FakeBackend;

beforeEach(() => {
  backend = new FakeBackend().install();
  backend.satellites = makeSatellites(120);
});

async function loginAsAdmin(): Promise<void> {
  await api.login({ email: ADMIN_EMAIL, password: ADMIN_PASSWORD });
  backend.calls.length = 0;
}

const CLIENTS = [
  {
    name: "public",
    read: api.getSatellites,
    path: "/api/satellites",
    credentials: undefined,
  },
  {
    name: "admin",
    read: adminApi.getSatellites,
    path: "/api/admin/satellites",
    credentials: "include",
  },
] as const;

describe.each(CLIENTS)("$name getSatellites", ({ read, path, credentials, name }) => {
  beforeEach(async () => {
    if (name === "admin") {
      await loginAsAdmin();
    }
  });

  function lastQuery(): URLSearchParams {
    return new URL(backend.calls[backend.calls.length - 1].url).searchParams;
  }

  it("asks for the default limit and no cursor", async () => {
    const page = await read();

    const query = lastQuery();
    expect([...query.keys()]).toEqual(["limit"]);
    expect(query.get("limit")).toBe(String(DEFAULT_SATELLITE_PAGE_LIMIT));
    expect(DEFAULT_SATELLITE_PAGE_LIMIT).toBe(50);
    expect(Array.isArray(page)).toBe(false);
    expect(page.items).toHaveLength(50);
    expect(page.items[0].id).toBe(1);
    expect(typeof page.next_cursor).toBe("string");
  });

  it("sends an explicit limit", async () => {
    const page = await read({ limit: 7 });

    expect(lastQuery().get("limit")).toBe("7");
    expect(page.items).toHaveLength(7);
  });

  it("sends the cursor unchanged as a query parameter", async () => {
    const first = await read({ limit: 10 });
    const second = await read({ limit: 10, cursor: first.next_cursor });

    expect(lastQuery().get("cursor")).toBe(first.next_cursor);
    expect(second.items[0].id).toBe(first.items[9].id + 3);
  });

  it.each([undefined, null, ""])(
    "leaves the cursor out when it is %j",
    async (cursor) => {
      await read({ limit: 5, cursor });

      expect(lastQuery().has("cursor")).toBe(false);
    }
  );

  it("encodes the cursor safely", async () => {
    await read({ cursor: "a+b/c=&limit=999" }).catch(() => undefined);

    const call = backend.calls[backend.calls.length - 1];
    expect(call.url).toContain("cursor=a%2Bb%2Fc%3D%26limit%3D999");
    expect(lastQuery().getAll("limit")).toEqual(["50"]);
  });

  it("walks every page once and ends with next_cursor null", async () => {
    const ids: number[] = [];
    let cursor: string | null = null;
    let pages = 0;
    do {
      const page: Awaited<ReturnType<typeof read>> = await read({
        limit: 50,
        cursor,
      });
      ids.push(...page.items.map((item) => item.id));
      cursor = page.next_cursor;
      pages += 1;
      // A client that ignores the cursor would loop forever.
      expect(pages).toBeLessThanOrEqual(10);
    } while (cursor !== null);

    expect(pages).toBe(3);
    expect(ids).toEqual(makeSatellites(120).map((item) => item.id));
  });

  it("returns an empty first page as an empty envelope", async () => {
    backend.satellites = [];

    await expect(read()).resolves.toEqual({ items: [], next_cursor: null });
  });

  it("rejects an invalid limit without a request", async () => {
    for (const limit of [0, 201, -1, 1.5, Number.NaN]) {
      await expect(read({ limit })).rejects.toBeInstanceOf(RangeError);
    }
    expect(backend.calls).toHaveLength(0);
  });

  it("passes a 422 for a cursor the backend rejects", async () => {
    const error = await read({ cursor: "not-a-cursor" }).catch(
      (e: unknown) => e
    );

    expect((error as ApiError).status).toBe(422);
  });

  it(`uses ${path} with no-store, ${credentials ?? "no"} credentials and no CSRF`, async () => {
    await read({ limit: 3, cursor: encodeFakeCursor(4) });

    const [call] = backend.calls;
    expect(call.method).toBe("GET");
    expect(call.path).toBe(path);
    expect(call.credentials).toBe(credentials);
    expect(call.cache).toBe("no-store");
    expect(call.headers.has("X-CSRF-Token")).toBe(false);
  });
});

describe("public satellite pages stay public", () => {
  it("never sends the admin session, also when an admin is signed in", async () => {
    await loginAsAdmin();

    await api.getSatellites({ limit: 5 });

    const [call] = backend.calls;
    expect(call.path).toBe("/api/satellites");
    expect(call.credentials).toBeUndefined();
  });
});

describe("admin satellite pages keep the session handling", () => {
  it("turns 401 into a session-expired error and notifies listeners", async () => {
    let notified = 0;
    const unsubscribe = onUnauthorized(() => {
      notified += 1;
    });

    const error = await adminApi.getSatellites().catch((e: unknown) => e);

    unsubscribe();
    expect((error as ApiError).status).toBe(401);
    expect((error as ApiError).message).toBe(SESSION_EXPIRED_MESSAGE);
    expect(notified).toBe(1);
  });

  it("passes 403 through without a session reset", async () => {
    backend.role = "viewer";
    await loginAsAdmin();
    let notified = 0;
    const unsubscribe = onUnauthorized(() => {
      notified += 1;
    });

    const error = await adminApi.getSatellites().catch((e: unknown) => e);

    unsubscribe();
    expect((error as ApiError).status).toBe(403);
    expect((error as ApiError).message).toBe("Admin privileges required");
    expect(notified).toBe(0);
  });
});

describe("satellitePageQuery", () => {
  it("builds the query with URLSearchParams", () => {
    expect(satellitePageQuery()).toBe("limit=50");
    expect(satellitePageQuery({ limit: 200 })).toBe("limit=200");
    expect(satellitePageQuery({ limit: 1, cursor: "djE6NDI" })).toBe(
      "limit=1&cursor=djE6NDI"
    );
  });
});

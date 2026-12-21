/**
 * Dashboard statistics (Phase 3.3E.9.6).
 *
 * The public dashboard takes its four counts from GET /api/stats and no
 * longer downloads the satellite, organization and source collections
 * just to count them. The constellation list is still loaded, because
 * the dashboard shows it as a table.
 */
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import Home from "@/app/page";
import { ApiError, api } from "@/lib/api";

import { FakeBackend } from "./fake-backend";
import { navigateTo } from "./navigation";

let backend: FakeBackend;

beforeEach(() => {
  backend = new FakeBackend().install();
  backend.constellations.push({
    id: 1,
    name: "Stats Constellation",
    slug: "stats-constellation",
    operator: null,
    description: null,
    website: null,
    category: { id: 1, name: "Communication", slug: "communication" },
  });
  backend.counts = { satellites: 1234, organizations: 7, sources: 42 };
  navigateTo("/");
});

function card(label: string) {
  const article = screen.getByText(label).closest("article");
  expect(article).not.toBeNull();
  return within(article as HTMLElement);
}

function cardValue(label: string): string | null {
  const article = screen.getByText(label).closest("article")!;
  return article.querySelectorAll("p")[1].textContent;
}

describe("dashboard statistics", () => {
  it("shows the counts from /api/stats", async () => {
    render(<Home />);

    expect(await card("Total satellites").findByText("1234")).toBeInTheDocument();
    expect(cardValue("Total constellations")).toBe("1");
    expect(cardValue("Total organizations")).toBe("7");
    expect(cardValue("Total sources")).toBe("42");
    // The constellation table is unchanged.
    expect(screen.getByRole("link", { name: "Stats Constellation" }))
      .toHaveAttribute("href", "/constellations/stats-constellation");
  });

  it("only requests the constellation list and the stats", async () => {
    render(<Home />);
    await card("Total satellites").findByText("1234");

    const requests = backend.calls.map((call) => `${call.method} ${call.path}`);
    expect(requests.sort()).toEqual([
      "GET /api/constellations",
      "GET /api/stats",
    ]);
    for (const call of backend.calls) {
      expect(call.credentials).toBeUndefined();
      expect(call.cache).toBe("no-store");
      expect(call.headers.has("X-CSRF-Token")).toBe(false);
    }
  });

  it("takes every count from the stats, not from a list length", async () => {
    vi.spyOn(api, "getStats").mockResolvedValue({
      constellations: 99,
      satellites: 0,
      organizations: 0,
      sources: 0,
    });

    render(<Home />);

    expect(
      await card("Total constellations").findByText("99")
    ).toBeInTheDocument();
    expect(cardValue("Total satellites")).toBe("0");
  });

  it("shows zero counts and the empty state for an empty database", async () => {
    backend.constellations.length = 0;
    backend.counts = { satellites: 0, organizations: 0, sources: 0 };

    render(<Home />);

    expect(
      await screen.findByText("No constellations available.")
    ).toBeInTheDocument();
    for (const label of [
      "Total constellations",
      "Total satellites",
      "Total organizations",
      "Total sources",
    ]) {
      expect(cardValue(label)).toBe("0");
    }
  });

  it("shows placeholders while loading", async () => {
    vi.spyOn(api, "getStats").mockReturnValue(new Promise(() => {}));

    render(<Home />);

    expect(screen.getByText("Loading dashboard data...")).toBeInTheDocument();
    expect(cardValue("Total satellites")).toBe("—");
    expect(cardValue("Total sources")).toBe("—");
  });

  it("shows the error and placeholders when the stats fail", async () => {
    vi.spyOn(api, "getStats").mockRejectedValue(
      new ApiError("Stats unavailable", 500, undefined, "http")
    );

    render(<Home />);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Stats unavailable"
    );
    expect(cardValue("Total satellites")).toBe("—");
    expect(cardValue("Total constellations")).toBe("—");
    expect(screen.queryByText("Stats Constellation")).toBeNull();
  });

  it("the stats endpoint is public only", async () => {
    expect(await api.getStats()).toEqual({
      constellations: 1,
      satellites: 1234,
      organizations: 7,
      sources: 42,
    });
    expect(backend.calls[0].path).toBe("/api/stats");
  });
});

describe("dashboard source", () => {
  const source = readFileSync(
    join(__dirname, "..", "app", "page.tsx"),
    "utf8"
  );

  it("no longer fetches collections only to count them", () => {
    expect(source).toMatch(/api\.getStats\(\)/);
    expect(source).not.toMatch(/getSatellites|getOrganizations|getSources/);
    expect(source).not.toMatch(/\.length,/);
  });

  it("uses only the public API client", () => {
    expect(source).not.toMatch(/adminApi|\/api\/admin/);
  });
});

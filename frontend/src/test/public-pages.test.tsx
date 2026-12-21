/**
 * The public site must keep working without login, and must not send
 * session cookies or CSRF tokens.
 */
import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import Home from "@/app/page";
import ConstellationDetail from "@/app/constellations/[slug]/constellation-detail";

import { FakeBackend } from "./fake-backend";
import { navigateTo } from "./navigation";

let backend: FakeBackend;

beforeEach(() => {
  backend = new FakeBackend().install();
  backend.constellations.push({
    id: 1,
    name: "Public Constellation",
    slug: "public-constellation",
    operator: "Operator",
    description: null,
    website: null,
    category: { id: 1, name: "Communication", slug: "communication" },
  });
});

function expectAnonymousRequestsOnly() {
  expect(backend.calls.length).toBeGreaterThan(0);
  for (const call of backend.calls) {
    expect(call.method).toBe("GET");
    expect(call.credentials).toBeUndefined();
    expect(call.headers.has("X-CSRF-Token")).toBe(false);
    expect(call.path.startsWith("/api/auth")).toBe(false);
    expect(call.path.startsWith("/api/admin")).toBe(false);
  }
}

describe("public pages without login", () => {
  it("renders the dashboard", async () => {
    navigateTo("/");

    render(<Home />);

    expect(
      await screen.findByText("Public Constellation")
    ).toBeInTheDocument();
    expectAnonymousRequestsOnly();
  });

  it("renders a constellation detail page", async () => {
    navigateTo("/constellations/public-constellation");

    render(<ConstellationDetail slug="public-constellation" />);

    await waitFor(() =>
      expect(
        screen.getAllByText("Public Constellation").length
      ).toBeGreaterThan(0)
    );
    expectAnonymousRequestsOnly();
  });
});

/**
 * Draft architecture versions are admin-only (Phase 3.3E.9.4).
 *
 * - The public constellation page never lists a draft and never selects
 *   one as the default version, also if a response were to contain one.
 * - With only drafts, the public page shows its empty state and loads no
 *   shells.
 * - The public page only uses the public API (no /api/admin, no
 *   credentials).
 * - Admin pages keep listing drafts through /api/admin.
 */
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import ConstellationDetail from "@/app/constellations/[slug]/constellation-detail";
import AdminLayout from "@/app/admin/layout";
import LoginForm from "@/app/admin/login/login-form";
import ArchitectureVersionList from "@/app/admin/constellations/[slug]/architecture-versions/architecture-version-list";
import { api } from "@/lib/api";
import {
  PUBLIC_ARCHITECTURE_VERSION_STATUSES,
  isPublicArchitectureVersion,
} from "@/lib/visibility";
import type { PublicArchitectureVersion } from "@/types/api";

import { ADMIN_EMAIL, ADMIN_PASSWORD, FakeBackend } from "./fake-backend";
import { navigateTo, navigation } from "./navigation";

const SLUG = "drafts";

let backend: FakeBackend;

function version(id: number, status: string, name: string) {
  return {
    id,
    name,
    status,
    valid_from: null,
    valid_until: null,
    notes: `INTERNAL note ${id}`,
  };
}

function shell(id: number, versionId: number, name: string) {
  return {
    id,
    architecture_version_id: versionId,
    name,
    altitude_km: 550,
    inclination_deg: 53,
    eccentricity: null,
    orbit_type: "LEO",
    plane_count: 0,
    satellites_per_plane: null,
    planned_satellite_count: null,
    raan_spacing_deg: null,
    mean_anomaly_spacing_deg: null,
    notes: null,
  };
}

beforeEach(() => {
  backend = new FakeBackend().install();
  backend.constellations.push({
    id: 1,
    name: "Draft Constellation",
    slug: SLUG,
    operator: null,
    description: null,
    website: null,
    category: { id: 1, name: "Communication", slug: "communication" },
  });
});

function publicCalls() {
  for (const call of backend.calls) {
    expect(call.method).toBe("GET");
    expect(call.credentials).toBeUndefined();
    expect(call.path.startsWith("/api/admin")).toBe(false);
    expect(call.path.startsWith("/api/auth")).toBe(false);
  }
  return backend.calls.map((call) => call.path);
}

function selectedVersionButton() {
  return screen.getByRole("button", { pressed: true });
}

describe("public constellation page and drafts", () => {
  it("does not list a draft and selects the first public version", async () => {
    // The draft comes first in the admin order; the public API leaves it out.
    backend.architectureVersions.set(SLUG, [
      version(10, "draft", "Secret draft"),
      version(11, "planned", "Planned version"),
      version(12, "operational", "Operational version"),
    ]);
    backend.shells.set(10, [shell(20, 10, "Draft shell")]);
    backend.shells.set(11, [shell(21, 11, "Planned shell")]);

    navigateTo(`/constellations/${SLUG}`);
    render(<ConstellationDetail slug={SLUG} />);

    expect(await screen.findByText("Planned shell")).toBeInTheDocument();
    expect(selectedVersionButton()).toHaveTextContent("Planned version");
    expect(screen.getByText("Operational version")).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/Secret draft|Draft shell/);
    expect(document.body.textContent).not.toMatch(/INTERNAL/);

    const paths = publicCalls();
    expect(paths).toContain(
      `/api/constellations/${SLUG}/architecture-versions/11/shells`
    );
    expect(paths.some((path) => path.includes("/architecture-versions/10")))
      .toBe(false);
  });

  it("shows the empty state when only drafts exist", async () => {
    backend.architectureVersions.set(SLUG, [
      version(10, "draft", "Secret draft"),
    ]);
    backend.shells.set(10, [shell(20, 10, "Draft shell")]);

    navigateTo(`/constellations/${SLUG}`);
    render(<ConstellationDetail slug={SLUG} />);

    expect(
      await screen.findByText("No architecture versions available.")
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { pressed: true })).toBeNull();
    expect(screen.queryByText("Orbital shells")).toBeNull();
    expect(document.body.textContent).not.toMatch(/Secret draft|Draft shell/);
    expect(publicCalls().some((path) => path.includes("/shells"))).toBe(false);
  });

  it("shows the empty state when no version exists at all", async () => {
    navigateTo(`/constellations/${SLUG}`);
    render(<ConstellationDetail slug={SLUG} />);

    expect(
      await screen.findByText("No architecture versions available.")
    ).toBeInTheDocument();
    publicCalls();
  });

  it.each(PUBLIC_ARCHITECTURE_VERSION_STATUSES)(
    "shows a %s version as the default selection",
    async (status) => {
      backend.architectureVersions.set(SLUG, [
        version(11, status, `Version ${status}`),
      ]);
      backend.shells.set(11, [shell(21, 11, `Shell ${status}`)]);

      navigateTo(`/constellations/${SLUG}`);
      render(<ConstellationDetail slug={SLUG} />);

      expect(await screen.findByText(`Shell ${status}`)).toBeInTheDocument();
      expect(selectedVersionButton()).toHaveTextContent(`Version ${status}`);
    }
  );

  it("never selects a draft, even if a response contained one", async () => {
    // A misbehaving backend that still sends a draft first.
    vi.spyOn(api, "getArchitectureVersions").mockResolvedValue([
      version(10, "draft", "Leaked draft"),
      version(11, "announced", "Announced version"),
    ] as unknown as PublicArchitectureVersion[]);
    backend.architectureVersions.set(SLUG, [
      version(11, "announced", "Announced version"),
    ]);

    navigateTo(`/constellations/${SLUG}`);
    render(<ConstellationDetail slug={SLUG} />);

    await waitFor(() =>
      expect(selectedVersionButton()).toHaveTextContent("Announced version")
    );
    expect(document.body.textContent).not.toMatch(/Leaked draft/);
  });

  it("shows the empty state if a response contained only drafts", async () => {
    vi.spyOn(api, "getArchitectureVersions").mockResolvedValue([
      version(10, "draft", "Leaked draft"),
    ] as unknown as PublicArchitectureVersion[]);

    navigateTo(`/constellations/${SLUG}`);
    render(<ConstellationDetail slug={SLUG} />);

    expect(
      await screen.findByText("No architecture versions available.")
    ).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/Leaked draft/);
  });
});

describe("public visibility allowlist", () => {
  it("contains every status except draft", () => {
    expect([...PUBLIC_ARCHITECTURE_VERSION_STATUSES].sort()).toEqual(
      ["announced", "operational", "planned", "superseded"]
    );
    expect(isPublicArchitectureVersion({ status: "draft" })).toBe(false);
    expect(isPublicArchitectureVersion({ status: "superseded" })).toBe(true);
  });
});

describe("admin pages keep access to drafts", () => {
  async function login() {
    navigateTo("/admin/login");
    const view = render(
      <AdminLayout>
        <LoginForm />
      </AdminLayout>
    );
    await userEvent.type(
      await screen.findByLabelText("E-mailadres"),
      ADMIN_EMAIL
    );
    await userEvent.type(screen.getByLabelText("Wachtwoord"), ADMIN_PASSWORD);
    await userEvent.click(screen.getByRole("button", { name: "Inloggen" }));
    await waitFor(() => expect(navigation.router.replace).toHaveBeenCalled());
    view.unmount();
    navigation.router.replace.mockClear();
  }

  it("lists draft and public versions through /api/admin", async () => {
    backend.architectureVersions.set(SLUG, [
      version(10, "draft", "Secret draft"),
      version(11, "planned", "Planned version"),
    ]);
    await login();
    backend.calls.length = 0;

    navigateTo(`/admin/constellations/${SLUG}/architecture-versions`);
    render(
      <AdminLayout>
        <ArchitectureVersionList slug={SLUG} />
      </AdminLayout>
    );

    expect(await screen.findByText("Secret draft")).toBeInTheDocument();
    expect(screen.getByText("Planned version")).toBeInTheDocument();
    const versionReads = backend.calls.filter((call) =>
      call.path.endsWith("/architecture-versions")
    );
    expect(versionReads.length).toBeGreaterThan(0);
    for (const call of versionReads) {
      expect(call.path).toBe(
        `/api/admin/constellations/${SLUG}/architecture-versions`
      );
      expect(call.credentials).toBe("include");
    }
  });

  it("the public API of the same backend hides the draft", async () => {
    backend.architectureVersions.set(SLUG, [
      version(10, "draft", "Secret draft"),
      version(11, "planned", "Planned version"),
    ]);
    backend.shells.set(10, [shell(20, 10, "Draft shell")]);

    const versions = await api.getArchitectureVersions(SLUG);
    const hidden = await api
      .getOrbitalShells(SLUG, 10)
      .then(() => null, (error: unknown) => error);
    const missing = await api
      .getOrbitalShells(SLUG, 999)
      .then(() => null, (error: unknown) => error);

    expect(versions.map((item) => item.id)).toEqual([11]);
    expect(versions[0]).not.toHaveProperty("notes");
    expect(hidden).toBeInstanceOf(Error);
    expect((hidden as Error).message).toBe((missing as Error).message);
  });
});

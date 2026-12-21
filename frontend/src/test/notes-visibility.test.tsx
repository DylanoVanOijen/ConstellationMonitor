/**
 * Internal admin notes (Phase 3.3E.9.3):
 *
 * - The public constellation page never renders notes of architecture
 *   versions, shells or planes, even if a response were to contain them.
 * - Admin pages keep showing and editing those notes through the admin
 *   API.
 */
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import ConstellationDetail from "@/app/constellations/[slug]/constellation-detail";
import ArchitectureVersionEdit from "@/app/admin/constellations/[slug]/architecture-versions/[versionId]/architecture-version-edit";
import ShellDetailPage from "@/app/admin/constellations/[slug]/architecture-versions/[versionId]/shells/[shellId]/shell-detail-page";
import PlaneDetailPage from "@/app/admin/constellations/[slug]/architecture-versions/[versionId]/shells/[shellId]/planes/[planeId]/plane-detail-page";
import { adminApi, api } from "@/lib/api";
import type {
  AdminArchitectureVersion,
  AdminOrbitalPlane,
  AdminOrbitalShell,
  Constellation,
  PublicArchitectureVersion,
  PublicOrbitalPlane,
  PublicOrbitalShell,
} from "@/types/api";

const constellation: Constellation = {
  id: 1,
  name: "Notes Constellation",
  slug: "notes",
  operator: null,
  description: "A public description.",
  website: null,
  category: { id: 1, name: "Communication", slug: "communication" },
};

const version: AdminArchitectureVersion = {
  id: 3,
  name: "Draft architecture",
  status: "draft",
  valid_from: null,
  valid_until: null,
  notes: "INTERNAL version note",
};

const shell: AdminOrbitalShell = {
  id: 5,
  architecture_version_id: 3,
  name: "Shell A",
  altitude_km: 550,
  inclination_deg: 53,
  eccentricity: null,
  orbit_type: "LEO",
  plane_count: 1,
  satellites_per_plane: 2,
  planned_satellite_count: 2,
  raan_spacing_deg: null,
  mean_anomaly_spacing_deg: null,
  notes: "INTERNAL shell note",
};

const plane: AdminOrbitalPlane = {
  id: 7,
  shell_id: 5,
  plane_number: 1,
  raan_deg: 10,
  inclination_deg: null,
  argument_of_perigee_deg: null,
  mean_anomaly_offset_deg: null,
  planned_satellite_count: 2,
  notes: "INTERNAL plane note",
};

describe("public constellation page", () => {
  it("never renders internal notes, even if a response contained them", async () => {
    // Simulate a misbehaving backend that still sends admin-shaped data.
    vi.spyOn(api, "getConstellation").mockResolvedValue(constellation);
    // A public (planned) version; drafts are never public (Phase 3.3E.9.4).
    vi.spyOn(api, "getArchitectureVersions").mockResolvedValue([
      {
        ...version,
        name: "Planned architecture",
        status: "planned",
      } as unknown as PublicArchitectureVersion,
    ]);
    vi.spyOn(api, "getOrbitalShells").mockResolvedValue([
      shell as unknown as PublicOrbitalShell,
    ]);
    vi.spyOn(api, "getOrbitalPlanes").mockResolvedValue([
      plane as unknown as PublicOrbitalPlane,
    ]);

    render(<ConstellationDetail slug="notes" />);

    expect(await screen.findByText("Shell A")).toBeInTheDocument();
    expect(await screen.findByText("Plane 1")).toBeInTheDocument();
    expect(screen.getAllByText("Planned architecture").length).toBeGreaterThan(0);
    // Public description stays visible.
    expect(screen.getByText("A public description.")).toBeInTheDocument();

    expect(document.body.textContent).not.toMatch(/INTERNAL/);
    expect(
      screen.queryByRole("columnheader", { name: /notes/i })
    ).toBeNull();
  });
});

describe("admin pages keep internal notes", () => {
  it("shows and saves the notes of an architecture version", async () => {
    vi.spyOn(adminApi, "getConstellation").mockResolvedValue(constellation);
    vi.spyOn(adminApi, "getArchitectureVersions").mockResolvedValue([version]);
    const update = vi
      .spyOn(api, "updateArchitectureVersion")
      .mockResolvedValue({ ...version, notes: "Revised internal note" });

    render(<ArchitectureVersionEdit slug="notes" versionId={3} />);

    const notes = (await screen.findByLabelText(/notes/i)) as HTMLTextAreaElement;
    expect(notes.value).toBe("INTERNAL version note");

    await userEvent.clear(notes);
    await userEvent.type(notes, "Revised internal note");
    await userEvent.click(screen.getByRole("button", { name: "Save changes" }));

    await waitFor(() => expect(update).toHaveBeenCalled());
    expect(update.mock.calls[0][2]).toMatchObject({
      notes: "Revised internal note",
    });
  });

  it("shows the notes of an orbital shell", async () => {
    vi.spyOn(adminApi, "getConstellation").mockResolvedValue(constellation);
    vi.spyOn(adminApi, "getArchitectureVersions").mockResolvedValue([version]);
    vi.spyOn(adminApi, "getOrbitalShells").mockResolvedValue([shell]);

    render(<ShellDetailPage slug="notes" versionId={3} shellId={5} />);

    const notes = (await screen.findByLabelText(/notes/i)) as HTMLTextAreaElement;
    expect(notes.value).toBe("INTERNAL shell note");
  });

  it("shows the notes of an orbital plane", async () => {
    vi.spyOn(adminApi, "getConstellation").mockResolvedValue(constellation);
    vi.spyOn(adminApi, "getArchitectureVersions").mockResolvedValue([version]);
    vi.spyOn(adminApi, "getOrbitalShells").mockResolvedValue([shell]);
    vi.spyOn(adminApi, "getOrbitalPlanes").mockResolvedValue([plane]);

    render(
      <PlaneDetailPage slug="notes" versionId={3} shellId={5} planeId={7} />
    );

    expect(
      (await screen.findAllByText("INTERNAL plane note")).length
    ).toBeGreaterThan(0);
    const notes = screen.getByLabelText(/notes/i) as HTMLTextAreaElement;
    expect(notes.value).toBe("INTERNAL plane note");
  });
});

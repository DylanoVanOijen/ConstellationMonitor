import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { adminApi, ApiError, api } from "@/lib/api";
import type {
  Constellation,
  SatelliteGeneration,
  SatelliteGenerationCreate,
} from "@/types/api";

import CreateSatelliteGeneration from "./create/create-generation";
import EditSatelliteGeneration from "./[generationId]/edit-generation";
import {
  formToPayload,
  formatValidity,
  generationToForm,
} from "./generation-form";
import SatelliteGenerationsList from "./page";

const category = { id: 1, name: "Navigation", slug: "navigation" };

const constellations: Constellation[] = [
  {
    id: 1,
    name: "Alpha",
    slug: "alpha",
    operator: null,
    description: null,
    website: null,
    category,
  },
  {
    id: 2,
    name: "Beta",
    slug: "beta",
    operator: null,
    description: null,
    website: null,
    category,
  },
];

function generation(
  overrides: Partial<SatelliteGeneration> = {}
): SatelliteGeneration {
  return {
    id: 7,
    constellation_id: 1,
    name: "Block 1",
    designation: "B1",
    manufacturer: "Demo Works",
    description: null,
    valid_from: "2020-01-01",
    valid_until: null,
    source_id: null,
    created_at: "2026-01-01T00:00:00Z",
    satellite_count: 3,
    ...overrides,
  };
}

beforeEach(() => {
  vi.spyOn(adminApi, "getConstellations").mockResolvedValue(constellations);
  vi.spyOn(adminApi, "getSources").mockResolvedValue([]);
});

describe("form helpers", () => {
  it("formats validity periods", () => {
    expect(formatValidity(null, null)).toBe("—");
    expect(formatValidity("2020-01-01", null)).toBe("2020-01-01 – present");
    expect(formatValidity(null, "2024-01-01")).toBe("? – 2024-01-01");
  });

  it("round-trips a generation through the form and trims values", () => {
    const values = generationToForm(generation());
    values.name = "  Block 1A ";
    values.manufacturer = "   ";

    expect(formToPayload(values)).toEqual({
      constellation_id: 1,
      name: "Block 1A",
      designation: "B1",
      manufacturer: null,
      description: null,
      valid_from: "2020-01-01",
      valid_until: null,
      source_id: null,
    });
  });
});

describe("SatelliteGenerationsList", () => {
  it("lists generations and filters by constellation", async () => {
    const getGenerations = vi
      .spyOn(adminApi, "getSatelliteGenerations")
      .mockImplementation(async (constellationId?: number) =>
        constellationId === 2
          ? [generation({ id: 8, constellation_id: 2, name: "Beta Gen" })]
          : [generation()]
      );

    render(<SatelliteGenerationsList />);

    const row = (await screen.findByText("Block 1")).closest("tr")!;
    expect(row).toHaveTextContent("Alpha");
    expect(row).toHaveTextContent("B1");
    expect(row).toHaveTextContent("Demo Works");
    expect(row).toHaveTextContent("2020-01-01 – present");
    expect(row).toHaveTextContent("3");
    expect(
      screen.getByText(/independent of architecture versions/)
    ).toBeInTheDocument();

    await userEvent.selectOptions(
      screen.getByLabelText("Constellation"),
      "2"
    );

    expect(await screen.findByText("Beta Gen")).toBeInTheDocument();
    expect(screen.queryByText("Block 1")).toBeNull();
    expect(getGenerations).toHaveBeenLastCalledWith(2);
    expect(
      screen.getByRole("link", { name: "Create generation" })
    ).toHaveAttribute(
      "href",
      "/admin/satellite-generations/create?constellation_id=2"
    );
  });

  it("shows an empty state", async () => {
    vi.spyOn(adminApi, "getSatelliteGenerations").mockResolvedValue([]);

    render(<SatelliteGenerationsList />);

    expect(
      await screen.findByText("No satellite generations found.")
    ).toBeInTheDocument();
  });
});

describe("CreateSatelliteGeneration", () => {
  it("validates required fields and the date range before submitting", async () => {
    const create = vi.spyOn(api, "createSatelliteGeneration");

    render(<CreateSatelliteGeneration />);
    await userEvent.click(
      await screen.findByRole("button", { name: "Create generation" })
    );

    expect(
      screen.getByText("Constellation is required")
    ).toBeInTheDocument();
    expect(screen.getByText("Name is required")).toBeInTheDocument();

    await userEvent.selectOptions(screen.getByLabelText(/Constellation/), "1");
    await userEvent.type(screen.getByLabelText(/Name/), "Block 1");
    await userEvent.type(screen.getByLabelText("Valid from"), "2024-01-02");
    await userEvent.type(screen.getByLabelText("Valid until"), "2024-01-01");
    await userEvent.click(
      screen.getByRole("button", { name: "Create generation" })
    );

    expect(
      screen.getByText("Valid until cannot be earlier than valid from")
    ).toBeInTheDocument();
    expect(create).not.toHaveBeenCalled();
  });

  it("creates a generation for the preselected constellation", async () => {
    const create = vi
      .spyOn(api, "createSatelliteGeneration")
      .mockImplementation(async (data: SatelliteGenerationCreate) =>
        generation({ ...(data as Partial<SatelliteGeneration>), id: 9, satellite_count: 0 })
      );

    render(<CreateSatelliteGeneration initialConstellationId="2" />);
    await userEvent.type(await screen.findByLabelText(/Name/), " Block 2 ");
    await userEvent.type(screen.getByLabelText("Designation"), "B2");
    await userEvent.click(
      screen.getByRole("button", { name: "Create generation" })
    );

    await waitFor(() => expect(create).toHaveBeenCalledTimes(1));
    expect(create.mock.calls[0][0]).toMatchObject({
      constellation_id: 2,
      name: "Block 2",
      designation: "B2",
      valid_from: null,
    });
    expect(await screen.findByRole("status")).toHaveTextContent(
      'Satellite generation "Block 2" created.'
    );
  });

  it("shows backend errors", async () => {
    vi.spyOn(api, "createSatelliteGeneration").mockRejectedValue(
      new ApiError("A satellite generation with this name already exists", 409)
    );

    render(<CreateSatelliteGeneration initialConstellationId="1" />);
    await userEvent.type(await screen.findByLabelText(/Name/), "Block 1");
    await userEvent.click(
      screen.getByRole("button", { name: "Create generation" })
    );

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "already exists"
    );
  });
});

describe("EditSatelliteGeneration", () => {
  it("updates a generation without sending constellation_id", async () => {
    vi.spyOn(adminApi, "getSatelliteGeneration").mockResolvedValue(generation());
    const update = vi
      .spyOn(api, "updateSatelliteGeneration")
      .mockResolvedValue(generation({ name: "Block 1A" }));

    render(<EditSatelliteGeneration generationId="7" />);

    const name = await screen.findByLabelText(/Name/);
    expect(screen.getByText("Alpha")).toBeInTheDocument();
    expect(
      screen.getByText("The constellation of a generation cannot be changed.")
    ).toBeInTheDocument();

    await userEvent.clear(name);
    await userEvent.type(name, "Block 1A");
    await userEvent.click(screen.getByRole("button", { name: "Save changes" }));

    await waitFor(() => expect(update).toHaveBeenCalledTimes(1));
    expect(update.mock.calls[0][0]).toBe(7);
    expect(update.mock.calls[0][1]).not.toHaveProperty("constellation_id");
    expect(update.mock.calls[0][1]).toMatchObject({ name: "Block 1A" });
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Satellite generation updated."
    );
  });

  it("shows not found for an unknown generation", async () => {
    vi.spyOn(adminApi, "getSatelliteGeneration").mockRejectedValue(
      new ApiError("Satellite generation not found", 404)
    );

    render(<EditSatelliteGeneration generationId="999" />);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Satellite generation not found"
    );
  });
});

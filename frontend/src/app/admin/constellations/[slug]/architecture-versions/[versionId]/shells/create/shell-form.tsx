"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { adminApi, api, ApiError } from "@/lib/api";
import type {
  AdminArchitectureVersion,
  Constellation,
  OrbitalShellCreate,
} from "@/types/api";

interface ShellCreateFormProps {
  slug: string;
  versionId: number;
}

interface FormValues {
  name: string;
  altitude_km: string;
  inclination_deg: string;
  eccentricity: string;
  orbit_type: string;
  plane_count: string;
  satellites_per_plane: string;
  planned_satellite_count: string;
  raan_spacing_deg: string;
  mean_anomaly_spacing_deg: string;
  notes: string;
}

interface FieldErrors {
  name?: string;
  altitude_km?: string;
  inclination_deg?: string;
  eccentricity?: string;
  orbit_type?: string;
  plane_count?: string;
  satellites_per_plane?: string;
  planned_satellite_count?: string;
  raan_spacing_deg?: string;
  mean_anomaly_spacing_deg?: string;
  notes?: string;
}

const emptyForm: FormValues = {
  name: "",
  altitude_km: "",
  inclination_deg: "",
  eccentricity: "",
  orbit_type: "",
  plane_count: "",
  satellites_per_plane: "",
  planned_satellite_count: "",
  raan_spacing_deg: "",
  mean_anomaly_spacing_deg: "",
  notes: "",
};

function parseOptionalNumber(value: string): number | null | undefined {
  if (value.trim() === "") return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : undefined;
}

function parseOptionalInteger(value: string): number | null | undefined {
  if (value.trim() === "") return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) && Number.isInteger(parsed)
    ? parsed
    : undefined;
}

function getErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 404) {
      return error.message || "Constellation or architecture version not found";
    }
    if (error.status === 409) {
      return error.message || "This action is not allowed in the current status";
    }
    if (error.status === 422) {
      return error.message || "The requested data is invalid";
    }
    return error.message || "Could not create orbital shell";
  }

  if (error instanceof TypeError) {
    return "Could not reach the server. Check your connection and try again.";
  }

  return error instanceof Error ? error.message : "Could not create orbital shell";
}

function inputClassName(hasError: boolean): string {
  return `w-full rounded-md border bg-slate-900 px-3 py-2 text-sm text-slate-100 focus:border-cyan-500 focus:outline-none focus:ring-1 focus:ring-cyan-500 disabled:opacity-70 ${
    hasError ? "border-red-500" : "border-slate-700"
  }`;
}

function statusClasses(status: string): string {
  if (status === "draft") return "bg-cyan-900/30 text-cyan-300";
  if (status === "announced") return "bg-blue-900/30 text-blue-300";
  if (status === "planned") return "bg-indigo-900/30 text-indigo-300";
  if (status === "operational") return "bg-emerald-900/30 text-emerald-300";
  return "bg-slate-900/30 text-slate-300";
}

export default function ShellCreateForm({
  slug,
  versionId,
}: ShellCreateFormProps) {
  const [constellation, setConstellation] = useState<Constellation | null>(
    null
  );
  const [version, setVersion] = useState<AdminArchitectureVersion | null>(null);
  const [form, setForm] = useState<FormValues>(emptyForm);
  const [errors, setErrors] = useState<FieldErrors>({});
  const [apiError, setApiError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const overviewHref = `/admin/constellations/${slug}/architecture-versions/${versionId}/shells`;
  const entryHref = "/admin/orbital-shells";

  useEffect(() => {
    async function loadData() {
      if (
        !slug ||
        !Number.isFinite(versionId) ||
        versionId <= 0
      ) {
        setError("Invalid constellation or architecture version ID.");
        setIsLoading(false);
        return;
      }

      try {
        const [constellationData, versionsData] = await Promise.all([
          adminApi.getConstellation(slug),
          adminApi.getArchitectureVersions(slug),
        ]);

        const foundVersion = versionsData.find(
          (item) => item.id === versionId
        );

        if (!foundVersion) {
          setError("Architecture version not found.");
          return;
        }

        setConstellation(constellationData);
        setVersion(foundVersion);
      } catch (err) {
        setError(getErrorMessage(err));
      } finally {
        setIsLoading(false);
      }
    }

    loadData();
  }, [slug, versionId]);

  const handleChange = (key: keyof FormValues, value: string) => {
    setForm((prev) => ({ ...prev, [key]: value }));
    setErrors((prev) => {
      if (!prev[key as keyof FieldErrors]) return prev;
      const next = { ...prev };
      delete next[key as keyof FieldErrors];
      return next;
    });
    setApiError(null);
    setSuccess(null);
  };

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (isSubmitting) return;

    setErrors({});
    setApiError(null);
    setSuccess(null);
    setIsSubmitting(true);

    const nextErrors: FieldErrors = {};
    const payload: OrbitalShellCreate = {
      name: "",
      altitude_km: null,
      inclination_deg: null,
      eccentricity: null,
      orbit_type: null,
      plane_count: null,
      satellites_per_plane: null,
      planned_satellite_count: null,
      raan_spacing_deg: null,
      mean_anomaly_spacing_deg: null,
      notes: null,
    };

    const name = form.name.trim();
    if (name === "") {
      nextErrors.name = "Shell name is required.";
    } else if (name.length > 150) {
      nextErrors.name = "Shell name cannot exceed 150 characters.";
    } else {
      payload.name = name;
    }

    const altitude = parseOptionalNumber(form.altitude_km);
    if (altitude === undefined) {
      nextErrors.altitude_km = "Altitude must be a number.";
    } else if (altitude !== null && altitude <= 0) {
      nextErrors.altitude_km = "Altitude must be greater than 0.";
    } else {
      payload.altitude_km = altitude;
    }

    const inclination = parseOptionalNumber(form.inclination_deg);
    if (inclination === undefined) {
      nextErrors.inclination_deg = "Inclination must be a number.";
    } else if (
      inclination !== null &&
      (inclination < 0 || inclination > 180)
    ) {
      nextErrors.inclination_deg =
        "Inclination must be between 0 and 180.";
    } else {
      payload.inclination_deg = inclination;
    }

    const eccentricity = parseOptionalNumber(form.eccentricity);
    if (eccentricity === undefined) {
      nextErrors.eccentricity = "Eccentricity must be a number.";
    } else if (
      eccentricity !== null &&
      (eccentricity < 0 || eccentricity >= 1)
    ) {
      nextErrors.eccentricity =
        "Eccentricity must be at least 0 and less than 1.";
    } else {
      payload.eccentricity = eccentricity;
    }

    const orbitType = form.orbit_type.trim();
    if (orbitType === "") {
      payload.orbit_type = null;
    } else if (orbitType.length > 50) {
      nextErrors.orbit_type = "Orbit type cannot exceed 50 characters.";
    } else {
      payload.orbit_type = orbitType;
    }

    const planeCount = parseOptionalInteger(form.plane_count);
    if (planeCount === undefined) {
      nextErrors.plane_count = "Plane count must be a whole number.";
    } else if (planeCount !== null && planeCount <= 0) {
      nextErrors.plane_count = "Plane count must be a positive whole number.";
    } else {
      payload.plane_count = planeCount;
    }

    const satellitesPerPlane = parseOptionalInteger(
      form.satellites_per_plane
    );
    if (satellitesPerPlane === undefined) {
      nextErrors.satellites_per_plane =
        "Satellites per plane must be a whole number.";
    } else if (
      satellitesPerPlane !== null &&
      satellitesPerPlane < 0
    ) {
      nextErrors.satellites_per_plane =
        "Satellites per plane must be a whole number of 0 or more.";
    } else {
      payload.satellites_per_plane = satellitesPerPlane;
    }

    const plannedSatelliteCount = parseOptionalInteger(
      form.planned_satellite_count
    );
    if (plannedSatelliteCount === undefined) {
      nextErrors.planned_satellite_count =
        "Planned satellite count must be a whole number.";
    } else if (
      plannedSatelliteCount !== null &&
      plannedSatelliteCount < 0
    ) {
      nextErrors.planned_satellite_count =
        "Planned satellite count must be a whole number of 0 or more.";
    } else {
      payload.planned_satellite_count = plannedSatelliteCount;
    }

    const raanSpacing = parseOptionalNumber(form.raan_spacing_deg);
    if (raanSpacing === undefined) {
      nextErrors.raan_spacing_deg = "RAAN spacing must be a number.";
    } else if (
      raanSpacing !== null &&
      (raanSpacing < 0 || raanSpacing >= 360)
    ) {
      nextErrors.raan_spacing_deg =
        "RAAN spacing must be at least 0 and less than 360.";
    } else {
      payload.raan_spacing_deg = raanSpacing;
    }

    const meanAnomalySpacing = parseOptionalNumber(
      form.mean_anomaly_spacing_deg
    );
    if (meanAnomalySpacing === undefined) {
      nextErrors.mean_anomaly_spacing_deg =
        "Mean anomaly spacing must be a number.";
    } else if (
      meanAnomalySpacing !== null &&
      (meanAnomalySpacing < 0 || meanAnomalySpacing >= 360)
    ) {
      nextErrors.mean_anomaly_spacing_deg =
        "Mean anomaly spacing must be at least 0 and less than 360.";
    } else {
      payload.mean_anomaly_spacing_deg = meanAnomalySpacing;
    }

    const notes = form.notes.trim();
    payload.notes = notes === "" ? null : notes;

    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      setIsSubmitting(false);
      return;
    }

    try {
      await api.createOrbitalShell(slug, versionId, payload);
      setForm(emptyForm);
      setErrors({});
      setApiError(null);
      setSuccess("Orbital shell created successfully.");
    } catch (err) {
      setApiError(getErrorMessage(err));
    } finally {
      setIsSubmitting(false);
    }
  };

  if (isLoading) {
    return (
      <main className="min-h-screen bg-slate-950 text-slate-100">
        <div className="mx-auto max-w-2xl px-4 py-10 sm:px-6 lg:px-8">
          <p
            aria-live="polite"
            className="mt-6 rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400"
          >
            Loading orbital shell form...
          </p>
        </div>
      </main>
    );
  }

  if (error || !constellation || !version) {
    return (
      <main className="min-h-screen bg-slate-950 text-slate-100">
        <div className="mx-auto max-w-2xl px-4 py-10 sm:px-6 lg:px-8">
          <p
            role="alert"
            className="mt-6 rounded-xl border border-red-900/70 bg-red-950/40 p-6 text-sm text-red-300"
          >
            {error || "Could not load orbital shell form."}
          </p>
          <Link
            href={entryHref}
            className="inline-flex items-center mt-4 text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline"
          >
            ← Back to orbital shells
          </Link>
        </div>
      </main>
    );
  }

  if (version.status !== "draft") {
    return (
      <main className="min-h-screen bg-slate-950 text-slate-100">
        <div className="mx-auto max-w-2xl px-4 py-10 sm:px-6 lg:px-8">
          <Link
            href={overviewHref}
            className="inline-flex items-center text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline mb-3"
          >
            ← Back to orbital shells
          </Link>

          <h2 className="text-2xl font-semibold text-white mb-2">
            Create orbital shell
          </h2>
          <p className="mt-1 text-slate-400 mb-6">
            Create a new orbital shell in {version.name} ({constellation.name}).
          </p>

          <div className="rounded-xl border border-amber-900/70 bg-amber-950/40 p-6">
            <p className="text-sm text-amber-300">
              Orbital shells can only be added while the architecture version
              is in draft status. This version is currently {version.status}.
            </p>
          </div>

          <Link
            href={overviewHref}
            className="inline-flex items-center mt-6 rounded-md border border-slate-700 bg-slate-900 px-4 py-2 text-sm font-medium text-slate-300 hover:border-cyan-700 hover:text-cyan-200 transition-colors"
          >
            ← Back to orbital shells
          </Link>
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-slate-950 text-slate-100">
      <div className="mx-auto max-w-2xl px-4 py-10 sm:px-6 lg:px-8">
        <Link
          href={overviewHref}
          className="inline-flex items-center text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline mb-3"
        >
          ← Back to orbital shells
        </Link>

        <h2 className="text-2xl font-semibold text-white mb-2">
          Create orbital shell
        </h2>
        <p className="mt-1 text-slate-400 mb-6">
          Create a new orbital shell in {version.name} ({constellation.name}).
        </p>

        {success && (
          <div
            role="status"
            className="mb-6 rounded-xl border border-green-900/70 bg-green-950/40 p-6 text-sm text-green-300"
          >
            <p>{success}</p>
            <Link
              href={overviewHref}
              className="mt-3 inline-flex items-center font-medium text-cyan-300 hover:text-cyan-200 hover:underline"
            >
              ← Back to orbital shells
            </Link>
          </div>
        )}

        {apiError && (
          <p
            role="alert"
            className="mb-6 rounded-xl border border-red-900/70 bg-red-950/40 p-6 text-sm text-red-300"
          >
            {apiError}
          </p>
        )}

        <div className="mb-6 rounded-xl border border-slate-800 bg-slate-900/80 p-4">
          <dl className="grid gap-x-4 gap-y-2 text-sm sm:grid-cols-2">
            <div className="col-span-2">
              <dt className="text-xs font-medium uppercase tracking-wider text-slate-500">
                Constellation
              </dt>
              <dd className="text-slate-100">{constellation.name}</dd>
            </div>
            <div className="col-span-2">
              <dt className="text-xs font-medium uppercase tracking-wider text-slate-500">
                Architecture version
              </dt>
              <dd className="text-slate-100">{version.name}</dd>
            </div>
            <div>
              <dt className="text-xs font-medium uppercase tracking-wider text-slate-500">
                Version status
              </dt>
              <dd className="flex items-center gap-2">
                <span
                  className={`inline-flex items-center rounded-full px-2 py-1 text-xs font-medium ${statusClasses(version.status)}`}
                >
                  {version.status}
                </span>
              </dd>
            </div>
          </dl>
        </div>

        <form onSubmit={handleSubmit} noValidate className="space-y-5">
          <div>
            <label
              htmlFor="name"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              Name <span className="text-red-500">*</span>
            </label>
            <input
              id="name"
              name="name"
              type="text"
              value={form.name}
              onChange={(e) => handleChange("name", e.target.value)}
              disabled={isSubmitting}
              required
              aria-invalid={Boolean(errors.name)}
              aria-describedby={errors.name ? "name-error" : undefined}
              className={inputClassName(Boolean(errors.name))}
            />
            {errors.name && (
              <p id="name-error" className="mt-1 text-xs text-red-400">
                {errors.name}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="altitude_km"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              Altitude (km)
            </label>
            <input
              id="altitude_km"
              name="altitude_km"
              type="text"
              inputMode="decimal"
              value={form.altitude_km}
              onChange={(e) => handleChange("altitude_km", e.target.value)}
              disabled={isSubmitting}
              aria-invalid={Boolean(errors.altitude_km)}
              aria-describedby={
                errors.altitude_km ? "altitude_km-error" : undefined
              }
              className={inputClassName(Boolean(errors.altitude_km))}
            />
            {errors.altitude_km && (
              <p id="altitude_km-error" className="mt-1 text-xs text-red-400">
                {errors.altitude_km}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="inclination_deg"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              Inclination (degrees)
            </label>
            <input
              id="inclination_deg"
              name="inclination_deg"
              type="text"
              inputMode="decimal"
              value={form.inclination_deg}
              onChange={(e) => handleChange("inclination_deg", e.target.value)}
              disabled={isSubmitting}
              aria-invalid={Boolean(errors.inclination_deg)}
              aria-describedby={
                errors.inclination_deg ? "inclination_deg-error" : undefined
              }
              className={inputClassName(Boolean(errors.inclination_deg))}
            />
            {errors.inclination_deg && (
              <p
                id="inclination_deg-error"
                className="mt-1 text-xs text-red-400"
              >
                {errors.inclination_deg}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="eccentricity"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              Eccentricity
            </label>
            <input
              id="eccentricity"
              name="eccentricity"
              type="text"
              inputMode="decimal"
              value={form.eccentricity}
              onChange={(e) => handleChange("eccentricity", e.target.value)}
              disabled={isSubmitting}
              aria-invalid={Boolean(errors.eccentricity)}
              aria-describedby={
                errors.eccentricity ? "eccentricity-error" : undefined
              }
              className={inputClassName(Boolean(errors.eccentricity))}
            />
            {errors.eccentricity && (
              <p id="eccentricity-error" className="mt-1 text-xs text-red-400">
                {errors.eccentricity}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="orbit_type"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              Orbit type
            </label>
            <input
              id="orbit_type"
              name="orbit_type"
              type="text"
              value={form.orbit_type}
              onChange={(e) => handleChange("orbit_type", e.target.value)}
              disabled={isSubmitting}
              aria-invalid={Boolean(errors.orbit_type)}
              aria-describedby={
                errors.orbit_type ? "orbit_type-error" : undefined
              }
              className={inputClassName(Boolean(errors.orbit_type))}
            />
            {errors.orbit_type && (
              <p id="orbit_type-error" className="mt-1 text-xs text-red-400">
                {errors.orbit_type}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="plane_count"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              Plane count
            </label>
            <input
              id="plane_count"
              name="plane_count"
              type="text"
              inputMode="numeric"
              value={form.plane_count}
              onChange={(e) => handleChange("plane_count", e.target.value)}
              disabled={isSubmitting}
              aria-invalid={Boolean(errors.plane_count)}
              aria-describedby={
                errors.plane_count ? "plane_count-error" : undefined
              }
              className={inputClassName(Boolean(errors.plane_count))}
            />
            {errors.plane_count && (
              <p id="plane_count-error" className="mt-1 text-xs text-red-400">
                {errors.plane_count}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="satellites_per_plane"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              Satellites per plane
            </label>
            <input
              id="satellites_per_plane"
              name="satellites_per_plane"
              type="text"
              inputMode="numeric"
              value={form.satellites_per_plane}
              onChange={(e) =>
                handleChange("satellites_per_plane", e.target.value)
              }
              disabled={isSubmitting}
              aria-invalid={Boolean(errors.satellites_per_plane)}
              aria-describedby={
                errors.satellites_per_plane
                  ? "satellites_per_plane-error"
                  : undefined
              }
              className={inputClassName(
                Boolean(errors.satellites_per_plane)
              )}
            />
            {errors.satellites_per_plane && (
              <p
                id="satellites_per_plane-error"
                className="mt-1 text-xs text-red-400"
              >
                {errors.satellites_per_plane}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="planned_satellite_count"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              Planned satellite count
            </label>
            <input
              id="planned_satellite_count"
              name="planned_satellite_count"
              type="text"
              inputMode="numeric"
              value={form.planned_satellite_count}
              onChange={(e) =>
                handleChange("planned_satellite_count", e.target.value)
              }
              disabled={isSubmitting}
              aria-invalid={Boolean(errors.planned_satellite_count)}
              aria-describedby={
                errors.planned_satellite_count
                  ? "planned_satellite_count-error"
                  : undefined
              }
              className={inputClassName(
                Boolean(errors.planned_satellite_count)
              )}
            />
            {errors.planned_satellite_count && (
              <p
                id="planned_satellite_count-error"
                className="mt-1 text-xs text-red-400"
              >
                {errors.planned_satellite_count}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="raan_spacing_deg"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              RAAN spacing (degrees)
            </label>
            <input
              id="raan_spacing_deg"
              name="raan_spacing_deg"
              type="text"
              inputMode="decimal"
              value={form.raan_spacing_deg}
              onChange={(e) => handleChange("raan_spacing_deg", e.target.value)}
              disabled={isSubmitting}
              aria-invalid={Boolean(errors.raan_spacing_deg)}
              aria-describedby={
                errors.raan_spacing_deg ? "raan_spacing_deg-error" : undefined
              }
              className={inputClassName(Boolean(errors.raan_spacing_deg))}
            />
            {errors.raan_spacing_deg && (
              <p
                id="raan_spacing_deg-error"
                className="mt-1 text-xs text-red-400"
              >
                {errors.raan_spacing_deg}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="mean_anomaly_spacing_deg"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              Mean anomaly spacing (degrees)
            </label>
            <input
              id="mean_anomaly_spacing_deg"
              name="mean_anomaly_spacing_deg"
              type="text"
              inputMode="decimal"
              value={form.mean_anomaly_spacing_deg}
              onChange={(e) =>
                handleChange("mean_anomaly_spacing_deg", e.target.value)
              }
              disabled={isSubmitting}
              aria-invalid={Boolean(errors.mean_anomaly_spacing_deg)}
              aria-describedby={
                errors.mean_anomaly_spacing_deg
                  ? "mean_anomaly_spacing_deg-error"
                  : undefined
              }
              className={inputClassName(
                Boolean(errors.mean_anomaly_spacing_deg)
              )}
            />
            {errors.mean_anomaly_spacing_deg && (
              <p
                id="mean_anomaly_spacing_deg-error"
                className="mt-1 text-xs text-red-400"
              >
                {errors.mean_anomaly_spacing_deg}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="notes"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              Notes
            </label>
            <textarea
              id="notes"
              name="notes"
              rows={3}
              value={form.notes}
              onChange={(e) => handleChange("notes", e.target.value)}
              disabled={isSubmitting}
              placeholder="Notes about this orbital shell"
              className={`${inputClassName(false)} resize-y`}
            />
            {errors.notes && (
              <p id="notes-error" className="mt-1 text-xs text-red-400">
                {errors.notes}
              </p>
            )}
          </div>

          <div className="flex gap-3 pt-4">
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex items-center rounded-md border border-slate-700 bg-slate-900 px-4 py-2 text-sm font-medium text-cyan-300 hover:border-cyan-700 hover:text-cyan-200 transition-colors disabled:opacity-70"
            >
              {isSubmitting ? "Creating..." : "Create shell"}
            </button>
            <Link
              href={overviewHref}
              className="inline-flex items-center rounded-md border border-slate-700 bg-slate-900 px-4 py-2 text-sm font-medium text-slate-300 hover:border-cyan-700 hover:text-cyan-200 transition-colors"
            >
              Cancel
            </Link>
          </div>
        </form>
      </div>
    </main>
  );
}
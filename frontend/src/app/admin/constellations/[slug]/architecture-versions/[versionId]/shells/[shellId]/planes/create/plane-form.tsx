"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { adminApi, api, ApiError } from "@/lib/api";
import type {
  AdminArchitectureVersion,
  AdminOrbitalShell,
  Constellation,
  OrbitalPlaneCreate,
} from "@/types/api";

interface PlaneFormProps {
  slug: string;
  versionId: number;
  shellId: number;
}

interface FormValues {
  plane_number: string;
  raan_deg: string;
  inclination_deg: string;
  argument_of_perigee_deg: string;
  mean_anomaly_offset_deg: string;
  planned_satellite_count: string;
  notes: string;
}

interface FieldErrors {
  plane_number?: string;
  raan_deg?: string;
  inclination_deg?: string;
  argument_of_perigee_deg?: string;
  mean_anomaly_offset_deg?: string;
  planned_satellite_count?: string;
}

const emptyForm: FormValues = {
  plane_number: "",
  raan_deg: "",
  inclination_deg: "",
  argument_of_perigee_deg: "",
  mean_anomaly_offset_deg: "",
  planned_satellite_count: "",
  notes: "",
};

function parseOptionalNumber(value: string): number | null | undefined {
  if (value.trim() === "") return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : undefined;
}

function getErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 404) {
      return (
        error.message ||
        "Constellation, architecture version, or orbital shell not found"
      );
    }
    if (error.status === 409) {
      return error.message || "This action is not allowed in the current status";
    }
    if (error.status === 422) {
      return error.message || "The requested data is invalid";
    }
    return error.message || "Could not create orbital plane";
  }

  if (error instanceof TypeError) {
    return "Could not reach the server. Check your connection and try again.";
  }

  return error instanceof Error ? error.message : "Could not create orbital plane";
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

export default function PlaneForm({ slug, versionId, shellId }: PlaneFormProps) {
  const [constellation, setConstellation] = useState<Constellation | null>(
    null
  );
  const [version, setVersion] = useState<AdminArchitectureVersion | null>(null);
  const [shell, setShell] = useState<AdminOrbitalShell | null>(null);
  const [form, setForm] = useState<FormValues>(emptyForm);
  const [errors, setErrors] = useState<FieldErrors>({});
  const [apiError, setApiError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    async function loadData() {
      if (
        !slug ||
        !Number.isFinite(versionId) ||
        versionId <= 0 ||
        !Number.isFinite(shellId) ||
        shellId <= 0
      ) {
        setError("Invalid constellation, architecture version, or orbital shell.");
        setIsLoading(false);
        return;
      }

      try {
        const [constellationData, versionsData, shellsData] = await Promise.all([
          adminApi.getConstellation(slug),
          adminApi.getArchitectureVersions(slug),
          adminApi.getOrbitalShells(slug, versionId),
        ]);

        const foundVersion = versionsData.find((item) => item.id === versionId);
        const foundShell = shellsData.find((item) => item.id === shellId);

        if (!foundVersion || !foundShell) {
          setError("Architecture version or orbital shell not found.");
          return;
        }

        setConstellation(constellationData);
        setVersion(foundVersion);
        setShell(foundShell);
      } catch (err) {
        setError(getErrorMessage(err));
      } finally {
        setIsLoading(false);
      }
    }

    loadData();
  }, [slug, versionId, shellId]);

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
    const payload: OrbitalPlaneCreate = {
      plane_number: 0,
      raan_deg: null,
      inclination_deg: null,
      argument_of_perigee_deg: null,
      mean_anomaly_offset_deg: null,
      planned_satellite_count: null,
      notes: null,
    };

    const planeNumber = Number(form.plane_number);
    if (form.plane_number.trim() === "") {
      nextErrors.plane_number = "Plane number is required.";
    } else if (!Number.isInteger(planeNumber) || planeNumber <= 0) {
      nextErrors.plane_number = "Plane number must be a positive integer.";
    } else {
      payload.plane_number = planeNumber;
    }

    const raan = parseOptionalNumber(form.raan_deg);
    if (raan === undefined) {
      nextErrors.raan_deg = "RAAN must be a number.";
    } else if (raan !== null && (raan < 0 || raan >= 360)) {
      nextErrors.raan_deg = "RAAN must be at least 0 and less than 360.";
    } else {
      payload.raan_deg = raan;
    }

    const inclination = parseOptionalNumber(form.inclination_deg);
    if (inclination === undefined) {
      nextErrors.inclination_deg = "Inclination must be a number.";
    } else if (
      inclination !== null &&
      (inclination < 0 || inclination > 180)
    ) {
      nextErrors.inclination_deg =
        "Inclination must be at least 0 and at most 180.";
    } else {
      payload.inclination_deg = inclination;
    }

    const argumentOfPerigee = parseOptionalNumber(
      form.argument_of_perigee_deg
    );
    if (argumentOfPerigee === undefined) {
      nextErrors.argument_of_perigee_deg =
        "Argument of perigee must be a number.";
    } else if (
      argumentOfPerigee !== null &&
      (argumentOfPerigee < 0 || argumentOfPerigee >= 360)
    ) {
      nextErrors.argument_of_perigee_deg =
        "Argument of perigee must be at least 0 and less than 360.";
    } else {
      payload.argument_of_perigee_deg = argumentOfPerigee;
    }

    const meanAnomalyOffset = parseOptionalNumber(
      form.mean_anomaly_offset_deg
    );
    if (meanAnomalyOffset === undefined) {
      nextErrors.mean_anomaly_offset_deg =
        "Mean anomaly offset must be a number.";
    } else if (
      meanAnomalyOffset !== null &&
      (meanAnomalyOffset < 0 || meanAnomalyOffset >= 360)
    ) {
      nextErrors.mean_anomaly_offset_deg =
        "Mean anomaly offset must be at least 0 and less than 360.";
    } else {
      payload.mean_anomaly_offset_deg = meanAnomalyOffset;
    }

    const plannedSatelliteCount = parseOptionalNumber(
      form.planned_satellite_count
    );
    if (plannedSatelliteCount === undefined) {
      nextErrors.planned_satellite_count =
        "Planned satellite count must be a number.";
    } else if (
      plannedSatelliteCount !== null &&
      (!Number.isInteger(plannedSatelliteCount) ||
        plannedSatelliteCount < 0)
    ) {
      nextErrors.planned_satellite_count =
        "Planned satellite count must be a whole number of 0 or more.";
    } else {
      payload.planned_satellite_count = plannedSatelliteCount;
    }

    payload.notes = form.notes.trim() || null;

    if (Object.keys(nextErrors).length > 0) {
      setErrors(nextErrors);
      setIsSubmitting(false);
      return;
    }

    try {
      await api.createOrbitalPlane(slug, versionId, shellId, payload);
      setForm(emptyForm);
      setErrors({});
      setApiError(null);
      setSuccess("Orbital plane created successfully.");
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
            Loading orbital plane form...
          </p>
        </div>
      </main>
    );
  }

  if (error || !constellation || !version || !shell) {
    return (
      <main className="min-h-screen bg-slate-950 text-slate-100">
        <div className="mx-auto max-w-2xl px-4 py-10 sm:px-6 lg:px-8">
          <p
            role="alert"
            className="mt-6 rounded-xl border border-red-900/70 bg-red-950/40 p-6 text-sm text-red-300"
          >
            {error || "Could not load orbital plane form."}
          </p>
          <Link
            href={`/admin/constellations/${slug}/architecture-versions/${versionId}/shells/${shellId}/planes`}
            className="inline-flex items-center mt-4 text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline"
          >
            ← Back to orbital planes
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
            href={`/admin/constellations/${slug}/architecture-versions/${versionId}/shells/${shellId}/planes`}
            className="inline-flex items-center text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline mb-3"
          >
            ← Back to orbital planes
          </Link>
          <div className="mt-6 rounded-xl border border-amber-900/70 bg-amber-950/40 p-6">
            <p className="text-sm text-amber-300">
              Only draft architecture versions can be used to create orbital
              planes. This version is currently {version.status}.
            </p>
          </div>
        </div>
      </main>
    );
  }

  const overviewHref = `/admin/constellations/${slug}/architecture-versions/${versionId}/shells/${shellId}/planes`;

  return (
    <main className="min-h-screen bg-slate-950 text-slate-100">
      <div className="mx-auto max-w-2xl px-4 py-10 sm:px-6 lg:px-8">
        <Link
          href={overviewHref}
          className="inline-flex items-center text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline mb-3"
        >
          ← Back to orbital planes
        </Link>

        <h2 className="text-2xl font-semibold text-white mb-2">
          Create orbital plane
        </h2>
        <p className="mt-1 text-slate-400 mb-6">
          Create a new orbital plane in {shell.name} of {version.name} (
          {constellation.name}).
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
              ← Back to orbital planes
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
            <div>
              <dt className="text-xs font-medium uppercase tracking-wider text-slate-500">
                Orbital shell
              </dt>
              <dd className="text-slate-100">{shell.name}</dd>
            </div>
          </dl>
        </div>

        <form onSubmit={handleSubmit} noValidate className="space-y-5">
          <div>
            <label
              htmlFor="plane_number"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              Plane number <span className="text-red-500">*</span>
            </label>
            <input
              id="plane_number"
              name="plane_number"
              type="text"
              inputMode="numeric"
              value={form.plane_number}
              onChange={(e) => handleChange("plane_number", e.target.value)}
              disabled={isSubmitting}
              aria-invalid={Boolean(errors.plane_number)}
              aria-describedby={
                errors.plane_number ? "plane_number-error" : undefined
              }
              className={inputClassName(Boolean(errors.plane_number))}
            />
            {errors.plane_number && (
              <p
                id="plane_number-error"
                className="mt-1 text-xs text-red-400"
              >
                {errors.plane_number}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="raan_deg"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              RAAN (degrees)
            </label>
            <input
              id="raan_deg"
              name="raan_deg"
              type="text"
              inputMode="decimal"
              value={form.raan_deg}
              onChange={(e) => handleChange("raan_deg", e.target.value)}
              disabled={isSubmitting}
              aria-invalid={Boolean(errors.raan_deg)}
              aria-describedby={errors.raan_deg ? "raan_deg-error" : undefined}
              className={inputClassName(Boolean(errors.raan_deg))}
            />
            {errors.raan_deg && (
              <p id="raan_deg-error" className="mt-1 text-xs text-red-400">
                {errors.raan_deg}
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
              htmlFor="argument_of_perigee_deg"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              Argument of perigee (degrees)
            </label>
            <input
              id="argument_of_perigee_deg"
              name="argument_of_perigee_deg"
              type="text"
              inputMode="decimal"
              value={form.argument_of_perigee_deg}
              onChange={(e) =>
                handleChange("argument_of_perigee_deg", e.target.value)
              }
              disabled={isSubmitting}
              aria-invalid={Boolean(errors.argument_of_perigee_deg)}
              aria-describedby={
                errors.argument_of_perigee_deg
                  ? "argument_of_perigee_deg-error"
                  : undefined
              }
              className={inputClassName(
                Boolean(errors.argument_of_perigee_deg)
              )}
            />
            {errors.argument_of_perigee_deg && (
              <p
                id="argument_of_perigee_deg-error"
                className="mt-1 text-xs text-red-400"
              >
                {errors.argument_of_perigee_deg}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="mean_anomaly_offset_deg"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              Mean anomaly offset (degrees)
            </label>
            <input
              id="mean_anomaly_offset_deg"
              name="mean_anomaly_offset_deg"
              type="text"
              inputMode="decimal"
              value={form.mean_anomaly_offset_deg}
              onChange={(e) =>
                handleChange("mean_anomaly_offset_deg", e.target.value)
              }
              disabled={isSubmitting}
              aria-invalid={Boolean(errors.mean_anomaly_offset_deg)}
              aria-describedby={
                errors.mean_anomaly_offset_deg
                  ? "mean_anomaly_offset_deg-error"
                  : undefined
              }
              className={inputClassName(
                Boolean(errors.mean_anomaly_offset_deg)
              )}
            />
            {errors.mean_anomaly_offset_deg && (
              <p
                id="mean_anomaly_offset_deg-error"
                className="mt-1 text-xs text-red-400"
              >
                {errors.mean_anomaly_offset_deg}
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
              placeholder="Notes about this orbital plane"
              className={`${inputClassName(false)} resize-y`}
            />
          </div>

          <div className="flex gap-3 pt-4">
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex items-center rounded-md border border-slate-700 bg-slate-900 px-4 py-2 text-sm font-medium text-cyan-300 hover:border-cyan-700 hover:text-cyan-200 transition-colors disabled:opacity-70"
            >
              {isSubmitting ? "Creating..." : "Create plane"}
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
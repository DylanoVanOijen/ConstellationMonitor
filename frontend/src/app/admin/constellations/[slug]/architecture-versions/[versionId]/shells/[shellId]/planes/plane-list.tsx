"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { adminApi, ApiError } from "@/lib/api";
import type {
  AdminArchitectureVersion,
  AdminOrbitalPlane,
  AdminOrbitalShell,
  Constellation,
} from "@/types/api";

interface PlaneListProps {
  slug: string;
  versionId: number;
  shellId: number;
}

function displayValue(value: number | string | null | undefined): string {
  if (value === null || value === undefined || value === "") return "—";
  return String(value);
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
    return error.message || "Could not retrieve orbital planes";
  }

  return error instanceof Error ? error.message : "Could not retrieve orbital planes";
}

function statusClasses(status: string): string {
  if (status === "draft") return "bg-cyan-900/30 text-cyan-300";
  if (status === "announced") return "bg-blue-900/30 text-blue-300";
  if (status === "planned") return "bg-indigo-900/30 text-indigo-300";
  if (status === "operational") return "bg-emerald-900/30 text-emerald-300";
  return "bg-slate-900/30 text-slate-300";
}

export default function PlaneList({
  slug,
  versionId,
  shellId,
}: PlaneListProps) {
  const [constellation, setConstellation] = useState<Constellation | null>(
    null
  );
  const [version, setVersion] = useState<AdminArchitectureVersion | null>(null);
  const [shell, setShell] = useState<AdminOrbitalShell | null>(null);
  const [planes, setPlanes] = useState<AdminOrbitalPlane[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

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
        const [constellationData, versionsData, shellsData, planesData] =
          await Promise.all([
            adminApi.getConstellation(slug),
            adminApi.getArchitectureVersions(slug),
            adminApi.getOrbitalShells(slug, versionId),
            adminApi.getOrbitalPlanes(slug, versionId, shellId),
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
        setPlanes(planesData);
      } catch (err) {
        setError(getErrorMessage(err));
      } finally {
        setIsLoading(false);
      }
    }

    loadData();
  }, [slug, versionId, shellId]);

  if (isLoading) {
    return (
      <main className="min-h-screen bg-slate-950 text-slate-100">
        <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
          <p
            aria-live="polite"
            className="mt-6 rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400"
          >
            Loading orbital planes...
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
            {error || "Orbital planes not found"}
          </p>
          <Link
            href={`/admin/constellations/${slug}/architecture-versions/${versionId}/shells`}
            className="inline-flex items-center mt-4 text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline"
          >
            ← Back to orbital shells
          </Link>
        </div>
      </main>
    );
  }

  const isDraft = version.status === "draft";

  return (
    <main className="min-h-screen bg-slate-950 text-slate-100">
      <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
        <Link
          href={`/admin/constellations/${slug}/architecture-versions/${versionId}/shells`}
          className="inline-flex items-center text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline mb-3"
        >
          ← Back to orbital shells
        </Link>

        <div className="flex items-center justify-between gap-4 mb-6">
          <div>
            <h2 className="text-2xl font-semibold text-white">Orbital planes</h2>
            <p className="mt-1 text-slate-400">
              Orbital planes for {version.name} in {shell.name} of{" "}
              {constellation.name}.
            </p>
          </div>
          {isDraft && (
            <Link
              href={`/admin/constellations/${slug}/architecture-versions/${versionId}/shells/${shellId}/planes/create`}
              className="inline-flex items-center rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm font-medium text-cyan-300 hover:border-cyan-700 hover:text-cyan-200 transition-colors"
            >
              Create plane
            </Link>
          )}
        </div>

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

        {planes.length === 0 ? (
          <p className="rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400">
            No orbital planes available for this orbital shell.
          </p>
        ) : (
          <div className="overflow-x-auto rounded-xl border border-slate-800">
            <table className="min-w-full divide-y divide-slate-800 text-left text-sm">
              <caption className="sr-only">
                Orbital planes for {version.name} in {shell.name} of{" "}
                {constellation.name}
              </caption>
              <thead className="bg-slate-900">
                <tr>
                  <th
                    scope="col"
                    className="px-5 py-4 font-medium text-slate-300"
                  >
                    Plane number
                  </th>
                  <th
                    scope="col"
                    className="px-5 py-4 font-medium text-slate-300"
                  >
                    RAAN (degrees)
                  </th>
                  <th
                    scope="col"
                    className="px-5 py-4 font-medium text-slate-300"
                  >
                    Inclination (degrees)
                  </th>
                  <th
                    scope="col"
                    className="px-5 py-4 font-medium text-slate-300"
                  >
                    Argument of perigee (degrees)
                  </th>
                  <th
                    scope="col"
                    className="px-5 py-4 font-medium text-slate-300"
                  >
                    Mean anomaly offset (degrees)
                  </th>
                  <th
                    scope="col"
                    className="px-5 py-4 font-medium text-slate-300"
                  >
                    Planned satellite count
                  </th>
                  <th
                    scope="col"
                    className="px-5 py-4 font-medium text-slate-300"
                  >
                    Notes
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800 bg-slate-950/40">
                {planes.map((plane) => (
                  <tr key={plane.id}>
                    <td className="whitespace-nowrap px-5 py-4 font-medium text-white">
                      <Link
                        href={`/admin/constellations/${slug}/architecture-versions/${versionId}/shells/${shellId}/planes/${plane.id}`}
                        className="text-cyan-300 hover:text-cyan-200 hover:underline"
                      >
                        {plane.plane_number}
                      </Link>
                    </td>
                    <td className="whitespace-nowrap px-5 py-4 text-slate-300">
                      {displayValue(plane.raan_deg)}
                    </td>
                    <td className="whitespace-nowrap px-5 py-4 text-slate-300">
                      {displayValue(plane.inclination_deg)}
                    </td>
                    <td className="whitespace-nowrap px-5 py-4 text-slate-300">
                      {displayValue(plane.argument_of_perigee_deg)}
                    </td>
                    <td className="whitespace-nowrap px-5 py-4 text-slate-300">
                      {displayValue(plane.mean_anomaly_offset_deg)}
                    </td>
                    <td className="whitespace-nowrap px-5 py-4 text-slate-300">
                      {displayValue(plane.planned_satellite_count)}
                    </td>
                    <td className="px-5 py-4 text-slate-300">
                      {displayValue(plane.notes)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </main>
  );
}
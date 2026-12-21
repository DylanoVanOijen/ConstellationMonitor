"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { adminApi, ApiError } from "@/lib/api";
import type { AdminArchitectureVersion, AdminOrbitalShell, Constellation } from "@/types/api";

interface ShellListProps {
  slug: string;
  versionId: number;
}

export default function ShellList({
  slug,
  versionId,
}: ShellListProps) {
  const [constellation, setConstellation] = useState<Constellation | null>(
    null
  );
  const [version, setVersion] = useState<AdminArchitectureVersion | null>(null);
  const [shells, setShells] = useState<AdminOrbitalShell[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadData() {
      if (!slug) {
        setError("Invalid constellation slug");
        setIsLoading(false);
        return;
      }

      try {
        const [constellationData, versionsData, shellsData] = await Promise.all([
          adminApi.getConstellation(slug),
          adminApi.getArchitectureVersions(slug),
          adminApi.getOrbitalShells(slug, versionId),
        ]);
        setConstellation(constellationData);
        const found = versionsData.find((v) => v.id === versionId);
        if (found) {
          setVersion(found);
        }
        setShells(shellsData);
      } catch (err) {
        if (err instanceof ApiError && err.status === 404) {
          setError("Constellation, architecture version, or shells not found");
        } else {
          setError(
            err instanceof Error
              ? err.message
              : "Could not retrieve orbital shells"
          );
        }
      } finally {
        setIsLoading(false);
      }
    }

    loadData();
  }, [slug, versionId]);

  if (isLoading) {
    return (
      <main className="min-h-screen bg-slate-950 text-slate-100">
        <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
          <p
            aria-live="polite"
            className="mt-6 rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400"
          >
            Loading orbital shells...
          </p>
        </div>
      </main>
    );
  }

  if (error || !constellation || !version) {
    return (
      <main className="min-h-screen bg-slate-950 text-slate-100">
        <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
          <p
            role="alert"
            className="mt-6 rounded-xl border border-red-900/70 bg-red-950/40 p-6 text-sm text-red-300"
          >
            {error || "Orbital shells not found"}
          </p>
          <Link
            href="/admin/orbital-shells"
            className="inline-flex items-center mt-4 text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline"
          >
            &larr; Back to orbital shells
          </Link>
        </div>
      </main>
    );
  }

  const isDraft = version.status === "draft";

  return (
    <main className="min-h-screen bg-slate-950 text-slate-100">
      <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between mb-8">
          <div>
            <Link
              href="/admin/orbital-shells"
              className="inline-flex items-center text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline mb-3"
            >
              &larr; Back to orbital shells
            </Link>

            <h2 className="text-2xl font-semibold text-white">
              Orbital shells
            </h2>
            <p className="mt-1 text-slate-400">
              Orbital shells for architecture version{" "}
              <span className="text-white">{version.name}</span>{" "}
              of constellation{" "}
              <span className="text-white">{constellation.name}</span>.
            </p>
          </div>
          {isDraft && (
            <Link
              href={`/admin/constellations/${slug}/architecture-versions/${versionId}/shells/create`}
              className="inline-flex items-center rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm font-medium text-cyan-300 hover:border-cyan-700 hover:text-cyan-200 transition-colors"
            >
              Create shell
            </Link>
          )}
        </div>

        <div className="mb-4 rounded-xl border border-slate-800 bg-slate-900/80 p-4">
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
                  className={`inline-flex items-center rounded-full px-2 py-1 text-xs font-medium ${
                    version.status === "draft"
                      ? "bg-cyan-900/30 text-cyan-300"
                      : version.status === "announced"
                      ? "bg-blue-900/30 text-blue-300"
                      : version.status === "planned"
                      ? "bg-indigo-900/30 text-indigo-300"
                      : version.status === "operational"
                      ? "bg-emerald-900/30 text-emerald-300"
                      : "bg-slate-900/30 text-slate-300"
                  }`}
                >
                  {version.status}
                </span>
              </dd>
            </div>
            {!isDraft && (
              <div className="col-span-2">
                <p className="text-sm text-amber-400">
                  Shells can only be created or modified when the architecture
                  version is in &quot;draft&quot; status.
                </p>
              </div>
            )}
          </dl>
        </div>

        {shells.length === 0 && (
          <p className="rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400">
            No orbital shells available for this architecture version.
          </p>
        )}

        {shells.length > 0 && (
          <div className="overflow-x-auto rounded-xl border border-slate-800">
            <table className="min-w-full divide-y divide-slate-800 text-left text-sm">
              <thead className="bg-slate-900">
                <tr>
                  <th className="px-5 py-4 font-medium text-slate-300">
                    Name
                  </th>
                  <th className="px-5 py-4 font-medium text-slate-300">
                    Altitude (km)
                  </th>
                  <th className="px-5 py-4 font-medium text-slate-300">
                    Inclination (deg)
                  </th>
                  <th className="px-5 py-4 font-medium text-slate-300">
                    Orbit type
                  </th>
                  <th className="px-5 py-4 font-medium text-slate-300">
                    Planes
                  </th>
                  <th className="px-5 py-4 font-medium text-slate-300">
                    Satellites per plane
                  </th>
                  <th className="px-5 py-4 font-medium text-slate-300 text-right">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800 bg-slate-950/40">
                {shells.map((shell) => (
                  <tr key={shell.id}>
                    <td className="whitespace-nowrap px-5 py-4 font-medium text-white">
                      {shell.name}
                    </td>
                    <td className="whitespace-nowrap px-5 py-4 text-slate-300">
                      {shell.altitude_km ?? "—"}
                    </td>
                    <td className="whitespace-nowrap px-5 py-4 text-slate-300">
                      {shell.inclination_deg ?? "—"}
                    </td>
                    <td className="whitespace-nowrap px-5 py-4 text-slate-300">
                      {shell.orbit_type ?? "—"}
                    </td>
                    <td className="whitespace-nowrap px-5 py-4 text-slate-300">
                      {shell.plane_count ?? "—"}
                    </td>
                    <td className="whitespace-nowrap px-5 py-4 text-slate-300">
                      {shell.satellites_per_plane ?? "—"}
                    </td>
                    <td className="whitespace-nowrap px-5 py-4 text-right">
                      <Link
                        href={`/admin/constellations/${slug}/architecture-versions/${versionId}/shells/${shell.id}`}
                        className="text-cyan-300 hover:text-cyan-200 hover:underline"
                      >
                        Edit
                      </Link>
                      <Link
                        href={`/admin/constellations/${slug}/architecture-versions/${versionId}/shells/${shell.id}/planes`}
                        className="ml-4 text-cyan-300 hover:text-cyan-200 hover:underline"
                      >
                        Planes
                      </Link>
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

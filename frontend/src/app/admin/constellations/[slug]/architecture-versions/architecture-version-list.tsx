"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { ApiError, api } from "@/lib/api";
import type {
  ArchitectureVersion,
  Constellation,
} from "@/types/api";

function formatLocalDateTime(iso: string | null): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (isNaN(date.getTime())) return "—";
  const months = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
  ];
  const month = months[date.getMonth()];
  const day = date.getDate();
  const year = date.getFullYear();
  const hours = String(date.getHours()).padStart(2, "0");
  const minutes = String(date.getMinutes()).padStart(2, "0");
  return `${month} ${day}, ${year} ${hours}:${minutes}`;
}

interface ArchitectureVersionListProps {
  slug: string;
}

export default function ArchitectureVersionList({
  slug,
}: ArchitectureVersionListProps) {

function formatLocalDateTime(iso: string | null): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (isNaN(date.getTime())) return "—";
  const months = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
  ];
  const month = months[date.getMonth()];
  const day = date.getDate();
  const year = date.getFullYear();
  const hours = String(date.getHours()).padStart(2, "0");
  const minutes = String(date.getMinutes()).padStart(2, "0");
  return `${month} ${day}, ${year} ${hours}:${minutes}`;
}

  const [constellation, setConstellation] = useState<Constellation | null>(
    null
  );
  const [versions, setVersions] = useState<ArchitectureVersion[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [constellationError, setConstellationError] = useState<
    string | null
  >(null);
  const [versionsError, setVersionsError] = useState<string | null>(null);

  useEffect(() => {
    async function loadData() {
      try {
        const [constellationData, versionsData] = await Promise.all([
          api.getConstellation(slug),
          api.getArchitectureVersions(slug),
        ]);
        setConstellation(constellationData);
        setVersions(versionsData);
      } catch (err) {
        if (err instanceof ApiError && err.status === 404) {
          setConstellationError("Constellation not found");
        } else {
          setConstellationError(
            err instanceof Error
              ? err.message
              : "Could not retrieve constellation"
          );
        }
        try {
          const versionsData = await api.getArchitectureVersions(slug);
          setVersions(versionsData);
        } catch (verErr) {
          setVersionsError(
            verErr instanceof Error
              ? verErr.message
              : "Could not retrieve architecture versions"
          );
        }
      } finally {
        setIsLoading(false);
      }
    }

    loadData();
  }, [slug]);

  if (isLoading) {
    return (
      <main className="min-h-screen bg-slate-950 text-slate-100">
        <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
          <p
            aria-live="polite"
            className="mt-6 rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400"
          >
            Loading architecture versions...
          </p>
        </div>
      </main>
    );
  }

  if (constellationError || !constellation) {
    return (
      <main className="min-h-screen bg-slate-950 text-slate-100">
        <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
          <p
            role="alert"
            className="mt-6 rounded-xl border border-red-900/70 bg-red-950/40 p-6 text-sm text-red-300"
          >
            {constellationError || "Constellation not found"}
          </p>
          <Link
            href="/admin/architecture-versions"
            className="inline-flex items-center mt-4 text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline"
          >
            ← Back to architecture versions
          </Link>
        </div>
      </main>
    );
  }

  if (versionsError) {
    return (
      <main className="min-h-screen bg-slate-950 text-slate-100">
        <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
          <Link
            href="/admin/architecture-versions"
            className="inline-flex items-center text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline mb-6"
          >
            ← Back to architecture versions
          </Link>

          <h2 className="text-2xl font-semibold text-white mb-6">
            Architecture versions for {constellation.name}
          </h2>

          <p
            role="alert"
            className="mt-6 rounded-xl border border-red-900/70 bg-red-950/40 p-6 text-sm text-red-300"
          >
            {versionsError}
          </p>
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-slate-950 text-slate-100">
      <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between mb-8">
          <div>
            <Link
              href="/admin/architecture-versions"
              className="inline-flex items-center text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline mb-3"
            >
              ← Back to architecture versions
            </Link>

            <h2 className="text-2xl font-semibold text-white">
              Architecture versions
            </h2>
            <p className="mt-1 text-slate-400">
              Manage architecture versions for {constellation.name}.
            </p>
          </div>
          <Link
            href={`/admin/constellations/${slug}/architecture-versions/create`}
            className="inline-flex items-center rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm font-medium text-cyan-300 hover:border-cyan-700 hover:text-cyan-200 transition-colors"
          >
            Create version
          </Link>
        </div>

        {versions.length === 0 && (
          <p className="rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400">
            No architecture versions available for this constellation.
          </p>
        )}

        {versions.length > 0 && (
          <div className="overflow-x-auto rounded-xl border border-slate-800">
            <table className="min-w-full divide-y divide-slate-800 text-left text-sm">
              <thead className="bg-slate-900">
                <tr>
                  <th className="px-5 py-4 font-medium text-slate-300">
                    Name
                  </th>
                  <th className="px-5 py-4 font-medium text-slate-300">
                    Status
                  </th>
                  <th className="px-5 py-4 font-medium text-slate-300">
                    Valid from
                  </th>
                  <th className="px-5 py-4 font-medium text-slate-300">
                    Valid until
                  </th>
                  <th className="px-5 py-4 font-medium text-slate-300">
                    Notes
                  </th>
                  <th className="px-5 py-4 font-medium text-slate-300 text-right">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800 bg-slate-950/40">
                {versions.map((version) => (
                  <tr key={version.id}>
                    <td className="whitespace-nowrap px-5 py-4 font-medium text-white">
                      {version.name}
                    </td>
                    <td className="whitespace-nowrap px-5 py-4">
                      <span
                        className={`inline-flex items-center rounded-full px-2 py-1 text-xs font-medium ${\n                          version.status === "draft"\n                            ? "bg-cyan-900/30 text-cyan-300"\n                            : version.status === "announced"\n                            ? "bg-blue-900/30 text-blue-300"\n                            : version.status === "planned"\n                            ? "bg-indigo-900/30 text-indigo-300"\n                            : version.status === "operational"\n                            ? "bg-emerald-900/30 text-emerald-300"\n                            : "bg-slate-900/30 text-slate-300"\n                        }`}\n                      >\n                        {version.status}\n                      </span>\n                    </td>\n                    <td className="whitespace-nowrap px-5 py-4 text-slate-300">\n                      {formatLocalDateTime(version.valid_from)}\n                    </td>\n                    <td className="whitespace-nowrap px-5 py-4 text-slate-300">\n                      {formatLocalDateTime(version.valid_until)}\n                    </td>\n                    <td className="px-5 py-4 text-slate-300">{version.notes ?? "—"}</td>\n                    <td className="whitespace-nowrap px-5 py-4 text-right">\n                      <Link\n                        href={`/admin/constellations/${slug}/architecture-versions/${version.id}`}\n                        className="text-cyan-300 hover:text-cyan-200 hover:underline"\n                      >\n                        Edit\n                      </Link>\n                    </td>\n                  </tr>\n                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </main>
  );
}

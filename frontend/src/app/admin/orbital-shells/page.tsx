"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { adminApi } from "@/lib/api";
import type {
  AdminArchitectureVersion,
  Constellation,
} from "@/types/api";

export default function OrbitalShellsEntry() {
  const [constellations, setConstellations] = useState<Constellation[]>([]);
  const [versions, setVersions] = useState<AdminArchitectureVersion[]>([]);
  const [selectedConstellation, setSelectedConstellation] = useState<
    Constellation | null
  >(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [versionsLoading, setVersionsLoading] = useState(false);
  const [versionsError, setVersionsError] = useState<string | null>(null);

  useEffect(() => {
    async function loadConstellations() {
      try {
        const data = await adminApi.getConstellations();
        setConstellations(data);
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : "Could not retrieve constellations"
        );
      } finally {
        setIsLoading(false);
      }
    }

    loadConstellations();
  }, []);

  const handleConstellationSelect = async (constellation: Constellation) => {
    setSelectedConstellation(constellation);
    setVersions([]);
    setVersionsError(null);
    setVersionsLoading(true);
    try {
      const data = await adminApi.getArchitectureVersions(constellation.slug);
      setVersions(data);
    } catch (err) {
      setVersionsError(
        err instanceof Error
          ? err.message
          : "Could not retrieve architecture versions"
      );
    } finally {
      setVersionsLoading(false);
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
            Loading constellations...
          </p>
        </div>
      </main>
    );
  }

  if (error) {
    return (
      <main className="min-h-screen bg-slate-950 text-slate-100">
        <div className="mx-auto max-w-2xl px-4 py-10 sm:px-6 lg:px-8">
          <p
            role="alert"
            className="mt-6 rounded-xl border border-red-900/70 bg-red-950/40 p-6 text-sm text-red-300"
          >
            {error}
          </p>
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-slate-950 text-slate-100">
      <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
        <h2 className="text-2xl font-semibold text-white mb-6">
          Orbital Shells
        </h2>
        <p className="mt-1 text-slate-400 mb-8">
          Select a constellation and an architecture version to manage its
          orbital shells.
        </p>

        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-6">
            <h3 className="text-lg font-semibold text-cyan-300 mb-4">
              Select constellation
            </h3>
            {constellations.length === 0 && (
              <p className="text-sm text-slate-400">
                No constellations available.
              </p>
            )}
            {constellations.map((c) => (
              <Link
                key={c.id}
                href={`/admin/constellations/${c.slug}/architecture-versions`}
                onClick={() => handleConstellationSelect(c)}
                className="block rounded-md border border-slate-700 bg-slate-900 px-4 py-3 text-sm font-medium text-white hover:border-cyan-700 hover:bg-slate-800 transition-colors"
              >
                {c.name}
                <span className="ml-2 text-xs font-mono text-cyan-300">
                  {c.slug}
                </span>
              </Link>
            ))}
          </div>

          {selectedConstellation && (
            <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-6 col-span-2">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-lg font-semibold text-cyan-300">
                  Select architecture version
                </h3>
                <Link
                  href="/admin/orbital-shells"
                  className="text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline"
                >
                  Change constellation
                </Link>
              </div>
              <p className="text-sm text-slate-400 mb-4">
                {selectedConstellation.name}
              </p>

              {versionsLoading && (
                <p className="text-sm text-slate-400">
                  Loading architecture versions...
                </p>
              )}

              {versionsError && (
                <p className="text-sm text-red-400">{versionsError}</p>
              )}

              {versions.length === 0 && !versionsLoading && !versionsError && (
                <p className="text-sm text-slate-400">
                  No architecture versions available for this constellation.
                </p>
              )}

              {versions.map((v) => (
                <Link
                  key={v.id}
                  href={`/admin/constellations/${selectedConstellation.slug}/architecture-versions/${v.id}/shells`}
                  className="block rounded-md border border-slate-700 bg-slate-900 px-4 py-3 text-sm font-medium text-white hover:border-cyan-700 hover:bg-slate-800 transition-colors"
                >
                  {v.name}
                  <span className="ml-2 inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium border border-slate-700 text-slate-300">
                    {v.status}
                  </span>
                </Link>
              ))}
            </div>
          )}
        </div>
      </div>
    </main>
  );
}
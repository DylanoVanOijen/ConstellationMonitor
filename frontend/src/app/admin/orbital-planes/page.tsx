"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { api } from "@/lib/api";
import type {
  ArchitectureVersion,
  Constellation,
  OrbitalShell,
} from "@/types/api";

export default function OrbitalPlanesEntry() {
  const [constellations, setConstellations] = useState<Constellation[]>([]);
  const [shells, setShells] = useState<OrbitalShell[]>([]);
  const [selectedConstellation, setSelectedConstellation] = useState<
    Constellation | null
  >(null);
  const [selectedVersion, setSelectedVersion] = useState<
    ArchitectureVersion | null
  >(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadConstellations() {
      try {
        const data = await api.getConstellations();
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
    setShells([]);
    setSelectedVersion(null);
    const versions = await api.getArchitectureVersions(constellation.slug);
    // We'll load shells when a version is selected
  };

  const handleVersionSelect = async (version: ArchitectureVersion) => {
    setSelectedVersion(version);
    const shells = await api.getOrbitalShells(selectedConstellation!.slug, version.id);
    setShells(shells);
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
          Orbital Planes
        </h2>
        <p className="mt-1 text-slate-400 mb-8">
          Select a constellation, architecture version, and orbital shell to manage
          its orbital planes.
        </p>

        {selectedConstellation && selectedVersion && (
          <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-6 mb-8">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-lg font-semibold text-cyan-300">
                  Constellation
                </h3>
                <p className="text-sm text-slate-300">{selectedConstellation.name}</p>
              </div>
              <div>
                <h3 className="text-lg font-semibold text-cyan-300">
                  Architecture version
                </h3>
                <p className="text-sm text-slate-300">
                  {selectedVersion.name} — {selectedVersion.status}
                </p>
              </div>
            </div>
            {selectedVersion.status !== "draft" && (
              <p className="text-sm text-amber-400">
                Planes can only be created or modified when the architecture
                version is in &quot;draft&quot; status.
              </p>
            )}
          </div>
        )}

        {selectedConstellation && selectedVersion && shells.length > 0 && (
          <div className="grid gap-4 mb-8">
            {shells.map((shell) => (
              <Link
                key={shell.id}
                href={`/admin/constellations/${selectedConstellation.slug}/architecture-versions/${selectedVersion.id}/shells/${shell.id}/planes`}
                className="block rounded-md border border-slate-700 bg-slate-900 px-4 py-3 text-sm font-medium text-white hover:border-cyan-700 hover:bg-slate-800 transition-colors"
              >
                {shell.name}
                <span className="ml-2 text-xs font-mono text-cyan-300">
                  {shell.name}
                </span>
              </Link>
            ))}
          </div>
        )}

        {selectedConstellation && selectedVersion && (
          <div>
            {shells.length === 0 && (
              <p className="text-sm text-slate-400">
                No orbital shells available for this architecture version.
              </p>
            )}
          </div>
        )}
      </div>
    </main>
  );
}

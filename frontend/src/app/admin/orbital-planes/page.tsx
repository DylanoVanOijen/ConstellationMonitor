"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { adminApi } from "@/lib/api";
import type {
  AdminArchitectureVersion,
  AdminOrbitalShell,
  Constellation,
} from "@/types/api";

function getErrorMessage(error: unknown): string {
  if (error instanceof Error) return error.message;
  return "Could not retrieve data";
}

function selectionClassName(isSelected: boolean): string {
  return `block w-full rounded-md border px-4 py-3 text-left text-sm font-medium transition-colors ${
    isSelected
      ? "border-cyan-600 bg-slate-800 text-white"
      : "border-slate-700 bg-slate-900 text-white hover:border-cyan-700 hover:bg-slate-800"
  }`;
}

export default function OrbitalPlanesEntry() {
  const [constellations, setConstellations] = useState<Constellation[]>([]);
  const [versions, setVersions] = useState<AdminArchitectureVersion[]>([]);
  const [shells, setShells] = useState<AdminOrbitalShell[]>([]);
  const [selectedConstellation, setSelectedConstellation] =
    useState<Constellation | null>(null);
  const [selectedVersion, setSelectedVersion] =
    useState<AdminArchitectureVersion | null>(null);
  const [selectedShell, setSelectedShell] = useState<AdminOrbitalShell | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isLoadingVersions, setIsLoadingVersions] = useState(false);
  const [isLoadingShells, setIsLoadingShells] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [versionsError, setVersionsError] = useState<string | null>(null);
  const [shellsError, setShellsError] = useState<string | null>(null);

  useEffect(() => {
    async function loadConstellations() {
      try {
        const data = await adminApi.getConstellations();
        setConstellations(data);
      } catch (err) {
        setError(getErrorMessage(err));
      } finally {
        setIsLoading(false);
      }
    }

    loadConstellations();
  }, []);

  const handleConstellationSelect = async (constellation: Constellation) => {
    setSelectedConstellation(constellation);
    setSelectedVersion(null);
    setSelectedShell(null);
    setVersions([]);
    setShells([]);
    setVersionsError(null);
    setShellsError(null);
    setIsLoadingVersions(true);

    try {
      const data = await adminApi.getArchitectureVersions(constellation.slug);
      setVersions(data);
    } catch (err) {
      setVersionsError(getErrorMessage(err));
    } finally {
      setIsLoadingVersions(false);
    }
  };

  const handleVersionSelect = async (version: AdminArchitectureVersion) => {
    if (!selectedConstellation) return;

    setSelectedVersion(version);
    setSelectedShell(null);
    setShells([]);
    setShellsError(null);
    setIsLoadingShells(true);

    try {
      const data = await adminApi.getOrbitalShells(
        selectedConstellation.slug,
        version.id
      );
      setShells(data);
    } catch (err) {
      setShellsError(getErrorMessage(err));
    } finally {
      setIsLoadingShells(false);
    }
  };

  const handleShellSelect = (shell: AdminOrbitalShell) => {
    setSelectedShell(shell);
  };

  const changeConstellation = () => {
    setSelectedConstellation(null);
    setSelectedVersion(null);
    setSelectedShell(null);
    setVersions([]);
    setShells([]);
    setVersionsError(null);
    setShellsError(null);
  };

  const changeVersion = () => {
    setSelectedVersion(null);
    setSelectedShell(null);
    setShells([]);
    setShellsError(null);
  };

  const changeShell = () => {
    setSelectedShell(null);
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
          Select a constellation, architecture version, and orbital shell to
          open its orbital planes.
        </p>

        <div className="grid gap-6 lg:grid-cols-3">
          <section className="rounded-xl border border-slate-800 bg-slate-900/80 p-6">
            <div className="mb-4 flex items-center justify-between gap-4">
              <h3 className="text-lg font-semibold text-cyan-300">
                Select constellation
              </h3>
              {selectedConstellation && (
                <button
                  type="button"
                  onClick={changeConstellation}
                  className="text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline"
                >
                  Change
                </button>
              )}
            </div>

            {constellations.length === 0 ? (
              <p className="text-sm text-slate-400">
                No constellations available.
              </p>
            ) : (
              <div className="grid gap-3">
                {constellations.map((constellation) => (
                  <button
                    key={constellation.id}
                    type="button"
                    onClick={() => handleConstellationSelect(constellation)}
                    className={selectionClassName(
                      selectedConstellation?.id === constellation.id
                    )}
                  >
                    <span className="flex items-center justify-between gap-4">
                      <span>{constellation.name}</span>
                      <span className="font-mono text-xs text-cyan-300">
                        {constellation.slug}
                      </span>
                    </span>
                  </button>
                ))}
              </div>
            )}
          </section>

          {selectedConstellation && (
            <section className="rounded-xl border border-slate-800 bg-slate-900/80 p-6 lg:col-span-2">
              <div className="mb-4 flex items-center justify-between gap-4">
                <h3 className="text-lg font-semibold text-cyan-300">
                  Select architecture version
                </h3>
                {selectedVersion ? (
                  <button
                    type="button"
                    onClick={changeVersion}
                    className="text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline"
                  >
                    Change version
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={changeConstellation}
                    className="text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline"
                  >
                    Change constellation
                  </button>
                )}
              </div>

              <p className="mb-4 text-sm text-slate-400">
                {selectedConstellation.name}
              </p>

              {isLoadingVersions && (
                <p
                  aria-live="polite"
                  className="text-sm text-slate-400"
                >
                  Loading architecture versions...
                </p>
              )}

              {versionsError && (
                <p role="alert" className="text-sm text-red-400">
                  {versionsError}
                </p>
              )}

              {!isLoadingVersions &&
                !versionsError &&
                versions.length === 0 && (
                  <p className="text-sm text-slate-400">
                    No architecture versions available for this constellation.
                  </p>
                )}

              {!isLoadingVersions &&
                !versionsError &&
                versions.length > 0 && (
                  <div className="grid gap-3">
                    {versions.map((version) => (
                      <button
                        key={version.id}
                        type="button"
                        onClick={() => handleVersionSelect(version)}
                        className={selectionClassName(
                          selectedVersion?.id === version.id
                        )}
                      >
                        <span className="flex items-center justify-between gap-4">
                          <span>{version.name}</span>
                          <span className="inline-flex items-center rounded-full border border-slate-700 px-2 py-0.5 text-xs font-medium text-slate-300">
                            {version.status}
                          </span>
                        </span>
                      </button>
                    ))}
                  </div>
                )}
            </section>
          )}

          {selectedVersion && (
            <section className="rounded-xl border border-slate-800 bg-slate-900/80 p-6 lg:col-span-3">
              <div className="mb-4 flex items-center justify-between gap-4">
                <h3 className="text-lg font-semibold text-cyan-300">
                  Select orbital shell
                </h3>
                {selectedShell ? (
                  <button
                    type="button"
                    onClick={changeShell}
                    className="text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline"
                  >
                    Change shell
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={changeVersion}
                    className="text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline"
                  >
                    Change version
                  </button>
                )}
              </div>

              <p className="mb-4 text-sm text-slate-400">
                {selectedVersion.name} — {selectedVersion.status}
              </p>

              {isLoadingShells && (
                <p aria-live="polite" className="text-sm text-slate-400">
                  Loading orbital shells...
                </p>
              )}

              {shellsError && (
                <p role="alert" className="text-sm text-red-400">
                  {shellsError}
                </p>
              )}

              {!isLoadingShells && !shellsError && shells.length === 0 && (
                <p className="text-sm text-slate-400">
                  No orbital shells available for this architecture version.
                </p>
              )}

              {!isLoadingShells && !shellsError && shells.length > 0 && (
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  {shells.map((shell) => (
                    <button
                      key={shell.id}
                      type="button"
                      onClick={() => handleShellSelect(shell)}
                      className={selectionClassName(
                        selectedShell?.id === shell.id
                      )}
                    >
                      <span className="flex items-center justify-between gap-4">
                        <span>{shell.name}</span>
                        <span className="font-mono text-xs text-slate-400">
                          #{shell.id}
                        </span>
                      </span>
                    </button>
                  ))}
                </div>
              )}
            </section>
          )}

          {selectedShell && selectedConstellation && selectedVersion && (
            <div className="rounded-xl border border-cyan-900/70 bg-cyan-950/20 p-6 lg:col-span-3">
              <h3 className="mb-2 text-lg font-semibold text-cyan-300">
                Selected orbital shell
              </h3>
              <p className="mb-4 text-sm text-slate-300">
                {selectedShell.name}
              </p>
              <Link
                href={`/admin/constellations/${selectedConstellation.slug}/architecture-versions/${selectedVersion.id}/shells/${selectedShell.id}/planes`}
                className="inline-flex items-center rounded-md border border-cyan-700 bg-cyan-950/40 px-4 py-2 text-sm font-medium text-cyan-300 transition-colors hover:bg-cyan-900/40"
              >
                Open orbital planes
              </Link>
            </div>
          )}
        </div>
      </div>
    </main>
  );
}
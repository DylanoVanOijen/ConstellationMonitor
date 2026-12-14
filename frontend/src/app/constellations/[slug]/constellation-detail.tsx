"use client";

import Link from "next/link";
import { Fragment, useEffect, useState } from "react";

import { ApiError, api } from "@/lib/api";
import type {
  ArchitectureVersion,
  Constellation,
  OrbitalPlane,
  OrbitalShell,
} from "@/types/api";

interface ConstellationDetailProps {
  slug: string;
}

interface OrbitalShellListProps {
  slug: string;
  versionId: number;
}

interface OrbitalPlaneListProps {
  slug: string;
  versionId: number;
  shellId: number;
}

function displayValue(value: string | number | null | undefined) {
  return value === null || value === undefined || value === ""
    ? "—"
    : String(value);
}

function OrbitalPlaneList({
  slug,
  versionId,
  shellId,
}: OrbitalPlaneListProps) {
  const [planes, setPlanes] = useState<OrbitalPlane[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadPlanes() {
      try {
        const data = await api.getOrbitalPlanes(
          slug,
          versionId,
          shellId
        );
        setPlanes(data);
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : "Could not retrieve orbital planes"
        );
      } finally {
        setIsLoading(false);
      }
    }

    loadPlanes();
  }, [slug, versionId, shellId]);

  if (isLoading) {
    return (
      <p aria-live="polite" className="p-4 text-sm text-slate-400">
        Loading planned orbital planes...
      </p>
    );
  }

  if (error) {
    return (
      <p
        role="alert"
        className="m-4 rounded-lg border border-red-900/70 bg-red-950/40 p-4 text-sm text-red-300"
      >
        {error}
      </p>
    );
  }

  if (planes.length === 0) {
    return (
      <p className="p-4 text-sm text-slate-400">
        No planned orbital planes available for this shell.
      </p>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[720px] text-left text-sm">
        <caption className="sr-only">
          Planned orbital planes for this shell
        </caption>
        <thead className="border-b border-slate-700 bg-slate-950/80 text-xs uppercase tracking-wider text-slate-400">
          <tr>
            <th scope="col" className="px-4 py-3 font-medium">
              Plane number
            </th>
            <th scope="col" className="px-4 py-3 font-medium">
              RAAN (degrees)
            </th>
            <th scope="col" className="px-4 py-3 font-medium">
              Active satellites
            </th>
            <th scope="col" className="px-4 py-3 font-medium">
              Planned satellite count
            </th>
            <th scope="col" className="px-4 py-3 font-medium">
              Notes
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800">
          {planes.map((plane) => (
            <tr key={plane.id} className="bg-slate-950/30">
              <td className="whitespace-nowrap px-4 py-3 pl-8 text-slate-200">
                Plane {displayValue(plane.plane_number)}
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-slate-300">
                {displayValue(plane.raan_deg)}
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-slate-400">
                —
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-slate-300">
                {displayValue(plane.planned_satellite_count)}
              </td>
              <td className="min-w-56 px-4 py-3 text-slate-300">
                {displayValue(plane.notes)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function OrbitalShellList({
  slug,
  versionId,
}: OrbitalShellListProps) {
  const [shells, setShells] = useState<OrbitalShell[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [allPlanesExpanded, setAllPlanesExpanded] = useState(true);

  useEffect(() => {
    async function loadShells() {
      try {
        const data = await api.getOrbitalShells(slug, versionId);
        setShells(data);
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : "Could not retrieve orbital shells"
        );
      } finally {
        setIsLoading(false);
      }
    }

    loadShells();
  }, [slug, versionId]);

  if (isLoading) {
    return (
      <p
        aria-live="polite"
        className="mt-5 rounded-lg border border-slate-800 bg-slate-900/60 p-5 text-sm text-slate-400"
      >
        Loading planned orbital shells...
      </p>
    );
  }

  if (error) {
    return (
      <p
        role="alert"
        className="mt-5 rounded-lg border border-red-900/70 bg-red-950/40 p-5 text-sm text-red-300"
      >
        {error}
      </p>
    );
  }

  if (shells.length === 0) {
    return (
      <p className="mt-5 rounded-lg border border-slate-800 bg-slate-900/60 p-5 text-sm text-slate-400">
        No planned orbital shells available for this architecture
        version.
      </p>
    );
  }

  return (
    <>
      <div className="mt-5 flex items-center justify-between gap-4">
        <button
          type="button"
          aria-expanded={allPlanesExpanded}
          aria-controls="orbital-shell-table"
          onClick={() =>
            setAllPlanesExpanded((current) => !current)
          }
          className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm font-medium text-cyan-300 hover:border-cyan-700 hover:text-cyan-200"
        >
          {allPlanesExpanded
            ? "Collapse all planes"
            : "Expand all planes"}
        </button>
        <span className="text-xs text-slate-500">
          Planned architecture values
        </span>
      </div>

      <div
        id="orbital-shell-table"
        className="mt-3 overflow-x-auto rounded-lg border border-slate-800"
      >
        <table className="w-full min-w-[1200px] text-left text-sm">
          <caption className="sr-only">
            Planned orbital shells for the selected architecture version
          </caption>
          <thead className="border-b border-slate-800 bg-slate-900 text-xs uppercase tracking-wider text-slate-400">
            <tr>
              <th scope="col" className="px-4 py-3 font-medium">
                Shell name
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Altitude (km)
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Inclination (degrees)
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Orbit type
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Eccentricity
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Planned number of planes
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Planned satellites per plane
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Planned satellite count
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                RAAN spacing (degrees)
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Mean anomaly spacing (degrees)
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Notes
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {shells.map((shell) => (
              <Fragment key={shell.id}>
                <tr className="border-l-2 border-cyan-700 bg-cyan-950/25">
                  <th
                    scope="row"
                    className="whitespace-nowrap px-4 py-3 font-semibold text-white"
                  >
                    <span className="block text-[0.65rem] tracking-[0.16em] text-cyan-400">
                      SHELL
                    </span>
                    <span className="mt-1 block">
                      {displayValue(shell.name)}
                    </span>
                  </th>
                  <td className="whitespace-nowrap px-4 py-3 text-slate-300">
                    {displayValue(shell.altitude_km)}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-slate-300">
                    {displayValue(shell.inclination_deg)}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-slate-300">
                    {displayValue(shell.orbit_type)}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-slate-300">
                    {displayValue(shell.eccentricity)}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-slate-300">
                    {displayValue(shell.plane_count)}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-slate-300">
                    {displayValue(shell.satellites_per_plane)}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-slate-300">
                    {displayValue(shell.planned_satellite_count)}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-slate-300">
                    {displayValue(shell.raan_spacing_deg)}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-slate-300">
                    {displayValue(shell.mean_anomaly_spacing_deg)}
                  </td>
                  <td className="min-w-56 px-4 py-3 text-slate-300">
                    {displayValue(shell.notes)}
                  </td>
                </tr>
                {allPlanesExpanded && (
                  <tr>
                    <td
                      colSpan={11}
                      className="border-t border-slate-800 bg-slate-950/70"
                    >
                      <OrbitalPlaneList
                        slug={slug}
                        versionId={versionId}
                        shellId={shell.id}
                      />
                    </td>
                  </tr>
                )}
              </Fragment>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

export default function ConstellationDetail({
  slug,
}: ConstellationDetailProps) {
  const [constellation, setConstellation] =
    useState<Constellation | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notFound, setNotFound] = useState(false);
  const [architectureVersions, setArchitectureVersions] =
    useState<ArchitectureVersion[]>([]);
  const [isArchitectureLoading, setIsArchitectureLoading] =
    useState(true);
  const [architectureError, setArchitectureError] =
    useState<string | null>(null);
  const [selectedArchitectureVersionId, setSelectedArchitectureVersionId] =
    useState<number | null>(null);

  useEffect(() => {
    async function loadConstellation() {
      try {
        const data = await api.getConstellation(slug);
        setConstellation(data);
      } catch (err) {
        if (err instanceof ApiError && err.status === 404) {
          setNotFound(true);
        } else {
          setError(
            err instanceof Error
              ? err.message
              : "Could not retrieve constellation"
          );
        }
      } finally {
        setIsLoading(false);
      }
    }

    loadConstellation();
  }, [slug]);

  useEffect(() => {
    if (!constellation) {
      return;
    }

    async function loadArchitectureVersions() {
      try {
        const data = await api.getArchitectureVersions(slug);
        setArchitectureVersions(data);
      } catch (err) {
        setArchitectureError(
          err instanceof Error
            ? err.message
            : "Could not retrieve architecture versions"
        );
      } finally {
        setIsArchitectureLoading(false);
      }
    }

    loadArchitectureVersions();
  }, [constellation, slug]);

  const selectedVersion =
    architectureVersions.find(
      (version) =>
        version.id === selectedArchitectureVersionId
    ) ?? architectureVersions[0];

  return (
    <main className="min-h-screen bg-slate-950 text-slate-100">
      <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
        <Link
          href="/"
          className="inline-flex items-center text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline"
        >
          ← Back to dashboard
        </Link>

        {isLoading && (
          <p
            aria-live="polite"
            className="mt-8 rounded-lg border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400"
          >
            Loading constellation...
          </p>
        )}

        {!isLoading && notFound && (
          <section
            role="alert"
            className="mt-8 rounded-lg border border-amber-900/70 bg-amber-950/30 p-6"
          >
            <h1 className="text-xl font-semibold text-amber-200">
              Constellation not found
            </h1>
            <p className="mt-2 text-sm text-amber-100/70">
              No constellation exists for the slug &ldquo;{slug}&rdquo;.
            </p>
          </section>
        )}

        {!isLoading && error && (
          <p
            role="alert"
            className="mt-8 rounded-lg border border-red-900/70 bg-red-950/40 p-6 text-sm text-red-300"
          >
            {error}
          </p>
        )}

        {!isLoading && !error && !notFound && constellation && (
          <>
            <section className="mt-8 border-b border-slate-800 pb-8">
              <p className="text-xs font-medium uppercase tracking-[0.2em] text-cyan-400">
                Constellation technical reference
              </p>
              <h1 className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">
                {constellation.name}
              </h1>

              <dl className="mt-6 grid gap-x-8 gap-y-4 text-sm sm:grid-cols-2 lg:grid-cols-3">
                <div>
                  <dt className="text-slate-400">Category</dt>
                  <dd className="mt-1 text-slate-100">
                    {constellation.category.name}
                  </dd>
                </div>
                <div>
                  <dt className="text-slate-400">Slug</dt>
                  <dd className="mt-1 font-mono text-cyan-300">
                    {constellation.slug}
                  </dd>
                </div>
              </dl>

              {constellation.description?.trim() && (
                <div className="mt-6">
                  <h2 className="text-sm font-medium text-slate-400">
                    Description
                  </h2>
                  <p className="mt-2 max-w-4xl leading-7 text-slate-300">
                    {constellation.description}
                  </p>
                </div>
              )}
            </section>

            <section className="mt-10">
              <h2 className="text-xl font-semibold">
                Architecture versions
              </h2>
              <p className="mt-1 text-sm text-slate-400">
                Select a version to inspect its planned orbital
                architecture.
              </p>

              {isArchitectureLoading && (
                <p
                  aria-live="polite"
                  className="mt-5 rounded-lg border border-slate-800 bg-slate-900/60 p-5 text-sm text-slate-400"
                >
                  Loading architecture versions...
                </p>
              )}

              {!isArchitectureLoading && architectureError && (
                <p
                  role="alert"
                  className="mt-5 rounded-lg border border-red-900/70 bg-red-950/40 p-5 text-sm text-red-300"
                >
                  {architectureError}
                </p>
              )}

              {!isArchitectureLoading &&
                !architectureError &&
                architectureVersions.length === 0 && (
                  <p className="mt-5 rounded-lg border border-slate-800 bg-slate-900/60 p-5 text-sm text-slate-400">
                    No architecture versions available.
                  </p>
                )}

              {!isArchitectureLoading &&
                !architectureError &&
                architectureVersions.length > 0 && (
                  <>
                    <div className="mt-5 overflow-x-auto rounded-lg border border-slate-800">
                      <table className="w-full min-w-[760px] text-left text-sm">
                        <caption className="sr-only">
                          Architecture versions for this constellation
                        </caption>
                        <thead className="border-b border-slate-800 bg-slate-900 text-xs uppercase tracking-wider text-slate-400">
                          <tr>
                            <th
                              scope="col"
                              className="px-4 py-3 font-medium"
                            >
                              Name
                            </th>
                            <th
                              scope="col"
                              className="px-4 py-3 font-medium"
                            >
                              Status
                            </th>
                            <th
                              scope="col"
                              className="px-4 py-3 font-medium"
                            >
                              Valid from
                            </th>
                            <th
                              scope="col"
                              className="px-4 py-3 font-medium"
                            >
                              Valid until
                            </th>
                            <th
                              scope="col"
                              className="px-4 py-3 font-medium"
                            >
                              Notes
                            </th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-800">
                          {architectureVersions.map((version) => {
                            const isSelected =
                              version.id === selectedVersion?.id;

                            return (
                              <tr
                                key={version.id}
                                className={
                                  isSelected
                                    ? "bg-cyan-950/30"
                                    : "bg-slate-950/40"
                                }
                              >
                                <th
                                  scope="row"
                                  className="whitespace-nowrap px-4 py-3 font-medium"
                                >
                                  <button
                                    type="button"
                                    aria-pressed={isSelected}
                                    onClick={() =>
                                      setSelectedArchitectureVersionId(
                                        version.id
                                      )
                                    }
                                    className="text-cyan-300 hover:text-cyan-200 hover:underline"
                                  >
                                    {version.name}
                                  </button>
                                </th>
                                <td className="whitespace-nowrap px-4 py-3 text-slate-300">
                                  {displayValue(version.status)}
                                </td>
                                <td className="whitespace-nowrap px-4 py-3 text-slate-300">
                                  {displayValue(version.valid_from)}
                                </td>
                                <td className="whitespace-nowrap px-4 py-3 text-slate-300">
                                  {displayValue(version.valid_until)}
                                </td>
                                <td className="min-w-72 px-4 py-3 text-slate-300">
                                  {displayValue(version.notes)}
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>

                    {selectedVersion && (
                      <section className="mt-8">
                        <h3 className="text-lg font-semibold text-white">
                          Orbital shells
                        </h3>
                        <p className="mt-1 text-sm text-slate-400">
                          Planned architecture for{" "}
                          <span className="text-slate-300">
                            {selectedVersion.name}
                          </span>
                          . These records are not observed satellite
                          data.
                        </p>

                        <OrbitalShellList
                          key={selectedVersion.id}
                          slug={slug}
                          versionId={selectedVersion.id}
                        />
                      </section>
                    )}
                  </>
                )}
            </section>
          </>
        )}
      </div>
    </main>
  );
}

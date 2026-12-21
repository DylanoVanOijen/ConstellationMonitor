"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { adminApi } from "@/lib/api";
import type { Constellation, SatelliteGeneration } from "@/types/api";

import {
  GENERATIONS_PATH,
  INDEPENDENCE_NOTE,
  formatValidity,
} from "./generation-form";

export default function SatelliteGenerationsList() {
  const [constellations, setConstellations] = useState<Constellation[]>([]);
  const [generations, setGenerations] = useState<SatelliteGeneration[]>([]);
  const [filter, setFilter] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    adminApi
      .getConstellations()
      .then(setConstellations)
      .catch((err: unknown) =>
        setError(
          err instanceof Error
            ? err.message
            : "Could not retrieve constellations"
        )
      );
  }, []);

  useEffect(() => {
    let cancelled = false;

    adminApi
      .getSatelliteGenerations(filter ? Number(filter) : undefined)
      .then((data) => {
        if (!cancelled) setGenerations(data);
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(
            err instanceof Error
              ? err.message
              : "Could not retrieve satellite generations"
          );
        }
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [filter]);

  const changeFilter = (value: string) => {
    setIsLoading(true);
    setError(null);
    setFilter(value);
  };

  const constellationNames = useMemo(
    () =>
      new Map(constellations.map((item) => [item.id, item.name] as const)),
    [constellations]
  );

  const createHref = filter
    ? `${GENERATIONS_PATH}/create?constellation_id=${filter}`
    : `${GENERATIONS_PATH}/create`;

  return (
    <main className="min-h-screen bg-slate-950 text-slate-100">
      <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-start justify-between gap-4 mb-6">
          <div>
            <h2 className="text-2xl font-semibold text-white">
              Satellite Generations
            </h2>
            <p className="mt-1 max-w-3xl text-sm text-slate-400">
              {INDEPENDENCE_NOTE}
            </p>
          </div>
          <Link
            href={createHref}
            className="inline-flex items-center rounded-md border border-slate-700 bg-slate-900 px-4 py-2 text-sm font-medium text-cyan-300 hover:border-cyan-700 hover:text-cyan-200 transition-colors"
          >
            Create generation
          </Link>
        </div>

        <div className="mb-6">
          <label
            htmlFor="constellation-filter"
            className="block text-sm font-medium text-slate-300 mb-1"
          >
            Constellation
          </label>
          <select
            id="constellation-filter"
            value={filter}
            onChange={(e) => changeFilter(e.target.value)}
            className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 focus:border-cyan-500 focus:outline-none focus:ring-1 focus:ring-cyan-500"
          >
            <option value="">All constellations</option>
            {constellations.map((constellation) => (
              <option key={constellation.id} value={constellation.id}>
                {constellation.name}
              </option>
            ))}
          </select>
        </div>

        {error && (
          <p
            role="alert"
            className="rounded-xl border border-red-900/70 bg-red-950/40 p-6 text-sm text-red-300"
          >
            {error}
          </p>
        )}

        {!error && isLoading && (
          <p
            aria-live="polite"
            className="rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400"
          >
            Loading satellite generations...
          </p>
        )}

        {!error && !isLoading && generations.length === 0 && (
          <p className="rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400">
            No satellite generations found.
          </p>
        )}

        {!error && !isLoading && generations.length > 0 && (
          <div className="overflow-x-auto rounded-xl border border-slate-800">
            <table className="min-w-full divide-y divide-slate-800 text-sm">
              <thead className="bg-slate-900/80 text-left text-xs uppercase tracking-wider text-slate-400">
                <tr>
                  <th scope="col" className="px-4 py-3">Name</th>
                  <th scope="col" className="px-4 py-3">Constellation</th>
                  <th scope="col" className="px-4 py-3">Designation</th>
                  <th scope="col" className="px-4 py-3">Manufacturer</th>
                  <th scope="col" className="px-4 py-3">Validity</th>
                  <th scope="col" className="px-4 py-3 text-right">
                    Satellites
                  </th>
                  <th scope="col" className="px-4 py-3">
                    <span className="sr-only">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800 bg-slate-950">
                {generations.map((generation) => (
                  <tr key={generation.id}>
                    <td className="px-4 py-3 font-medium text-cyan-300">
                      {generation.name}
                    </td>
                    <td className="px-4 py-3 text-slate-300">
                      {constellationNames.get(generation.constellation_id) ??
                        `#${generation.constellation_id}`}
                    </td>
                    <td className="px-4 py-3 font-mono text-slate-300">
                      {generation.designation ?? "—"}
                    </td>
                    <td className="px-4 py-3 text-slate-300">
                      {generation.manufacturer ?? "—"}
                    </td>
                    <td className="px-4 py-3 text-slate-300">
                      {formatValidity(
                        generation.valid_from,
                        generation.valid_until
                      )}
                    </td>
                    <td className="px-4 py-3 text-right tabular-nums text-slate-300">
                      {generation.satellite_count}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Link
                        href={`${GENERATIONS_PATH}/${generation.id}`}
                        className="text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline"
                        aria-label={`Edit ${generation.name}`}
                      >
                        Edit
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

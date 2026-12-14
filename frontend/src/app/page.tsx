"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { api } from "@/lib/api";
import type {
  Constellation,
  Organization,
  Satellite,
  Source,
} from "@/types/api";

interface DashboardData {
  constellations: Constellation[];
  satellites: Satellite[];
  organizations: Organization[];
  sources: Source[];
}

export default function Home() {
  const [dashboardData, setDashboardData] =
    useState<DashboardData | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadDashboardData() {
      try {
        const [
          constellations,
          satellites,
          organizations,
          sources,
        ] = await Promise.all([
          api.getConstellations(),
          api.getSatellites(),
          api.getOrganizations(),
          api.getSources(),
        ]);

        setDashboardData({
          constellations,
          satellites,
          organizations,
          sources,
        });
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : "Could not retrieve dashboard data"
        );
      } finally {
        setIsLoading(false);
      }
    }

    loadDashboardData();
  }, []);

  const statistics = [
    {
      label: "Total constellations",
      value: dashboardData?.constellations.length,
    },
    {
      label: "Total satellites",
      value: dashboardData?.satellites.length,
    },
    {
      label: "Total organizations",
      value: dashboardData?.organizations.length,
    },
    {
      label: "Total sources",
      value: dashboardData?.sources.length,
    },
  ];

  return (
    <main className="min-h-screen bg-slate-950 text-slate-100">
      <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
        <header>
          <p className="text-sm font-medium uppercase tracking-[0.2em] text-cyan-400">
            Space monitoring
          </p>
          <h1 className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">
            Constellation Monitor
          </h1>
          <p className="mt-3 max-w-2xl text-sm leading-6 text-slate-400 sm:text-base">
            Live overview of constellation, satellite, organization and
            source records from the monitoring API.
          </p>
        </header>

        <section
          aria-label="Dashboard statistics"
          className="mt-8 grid gap-4 sm:grid-cols-2 xl:grid-cols-4"
        >
          {statistics.map((statistic) => (
            <article
              key={statistic.label}
              className="rounded-xl border border-slate-800 bg-slate-900/80 p-5 shadow-lg shadow-black/20"
            >
              <p className="text-sm text-slate-400">
                {statistic.label}
              </p>
              <p
                aria-live="polite"
                className="mt-3 text-3xl font-semibold text-white"
              >
                {isLoading || error ? "—" : statistic.value}
              </p>
            </article>
          ))}
        </section>

        <section className="mt-10">
          <div>
            <h2 className="text-xl font-semibold">
              Constellation overview
            </h2>
            <p className="mt-1 text-sm text-slate-400">
              Registered constellation records and categories.
            </p>
          </div>

          {isLoading && (
            <p
              aria-live="polite"
              className="mt-6 rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400"
            >
              Loading dashboard data...
            </p>
          )}

          {!isLoading && error && (
            <p
              role="alert"
              className="mt-6 rounded-xl border border-red-900/70 bg-red-950/40 p-6 text-sm text-red-300"
            >
              {error}
            </p>
          )}

          {!isLoading &&
            !error &&
            dashboardData?.constellations.length === 0 && (
              <p className="mt-6 rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400">
                No constellations available.
              </p>
            )}

          {!isLoading &&
            !error &&
            dashboardData &&
            dashboardData.constellations.length > 0 && (
              <div className="mt-6 overflow-x-auto rounded-xl border border-slate-800">
                <table className="min-w-full divide-y divide-slate-800 text-left text-sm">
                  <thead className="bg-slate-900">
                    <tr>
                      <th className="px-5 py-4 font-medium text-slate-300">
                        Name
                      </th>
                      <th className="px-5 py-4 font-medium text-slate-300">
                        Slug
                      </th>
                      <th className="px-5 py-4 font-medium text-slate-300">
                        Category
                      </th>
                      <th className="px-5 py-4 font-medium text-slate-300">
                        Description
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800 bg-slate-950/40">
                    {dashboardData.constellations.map(
                      (constellation) => (
                        <tr key={constellation.id}>
                          <td className="whitespace-nowrap px-5 py-4 font-medium text-white">
                            <Link
                              href={`/constellations/${constellation.slug}`}
                              className="text-cyan-300 hover:text-cyan-200 hover:underline"
                            >
                              {constellation.name}
                            </Link>
                          </td>
                          <td className="whitespace-nowrap px-5 py-4 font-mono text-cyan-300">
                            {constellation.slug}
                          </td>
                          <td className="whitespace-nowrap px-5 py-4 text-slate-300">
                            {constellation.category.name}
                          </td>
                          <td className="max-w-xl px-5 py-4 text-slate-400">
                            {constellation.description ??
                              "No description available"}
                          </td>
                        </tr>
                      )
                    )}
                  </tbody>
                </table>
              </div>
            )}
        </section>
      </div>
    </main>
  );
}
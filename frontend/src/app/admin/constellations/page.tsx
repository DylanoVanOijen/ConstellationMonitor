"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { adminApi } from "@/lib/api";
import type { Constellation } from "@/types/api";

export default function ConstellationsList() {
  const [constellations, setConstellations] = useState<Constellation[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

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

  if (isLoading) {
    return (
      <main className="min-h-screen bg-slate-950 text-slate-100">
        <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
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
        <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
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
        <div className="flex items-center justify-between mb-8">
          <div>
            <h2 className="text-2xl font-semibold text-white">
              Constellations
            </h2>
            <p className="mt-1 text-slate-400">
              Manage constellation names, operators and categories.
            </p>
          </div>
          <Link
            href="/admin/constellations/create"
            className="inline-flex items-center rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm font-medium text-cyan-300 hover:border-cyan-700 hover:text-cyan-200 transition-colors"
          >
            Create constellation
          </Link>
        </div>

        {constellations.length === 0 && (
          <p className="rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400">
            No constellations available.
          </p>
        )}

        {constellations.length > 0 && (
          <div className="overflow-x-auto rounded-xl border border-slate-800">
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
                    Operator
                  </th>
                  <th className="px-5 py-4 font-medium text-slate-300">
                    Category
                  </th>
                  <th className="px-5 py-4 font-medium text-slate-300 text-right">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800 bg-slate-950/40">
                {constellations.map((constellation) => (
                  <tr key={constellation.id}>
                    <td className="whitespace-nowrap px-5 py-4 font-medium text-white">
                      {constellation.name}
                    </td>
                    <td className="whitespace-nowrap px-5 py-4 font-mono text-cyan-300">
                      {constellation.slug}
                    </td>
                    <td className="whitespace-nowrap px-5 py-4 text-slate-300">
                      {constellation.operator ?? "—"}
                    </td>
                    <td className="whitespace-nowrap px-5 py-4 text-slate-300">
                      {constellation.category.name}
                    </td>
                    <td className="whitespace-nowrap px-5 py-4 text-right">
                      <Link
                        href={`/admin/constellations/${constellation.slug}`}
                        className="text-cyan-300 hover:text-cyan-200 hover:underline"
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
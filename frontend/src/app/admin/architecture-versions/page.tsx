"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { adminApi } from "@/lib/api";
import type { Constellation } from "@/types/api";

export default function ArchitectureVersionsEntry() {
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
          Architecture Versions
        </h2>
        <p className="mt-1 text-slate-400 mb-8">
          Select a constellation to manage its architecture versions.
        </p>

        {constellations.length === 0 && (
          <p className="rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400">
            No constellations available.
          </p>
        )}

        {constellations.length > 0 && (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {constellations.map((constellation) => (
              <Link
                key={constellation.id}
                href={`/admin/constellations/${constellation.slug}/architecture-versions`}
                className="block rounded-xl border border-slate-800 bg-slate-900/80 p-6 hover:border-cyan-700 hover:bg-slate-800/60 transition-colors"
              >
                <h3 className="text-lg font-semibold text-cyan-300 group-hover:text-cyan-200">
                  {constellation.name}
                </h3>
                <p className="mt-1 text-sm font-mono text-cyan-300">
                  {constellation.slug}
                </p>
                <p className="mt-2 text-sm text-slate-400">
                  {constellation.category.name}
                </p>
              </Link>
            ))}
          </div>
        )}
      </div>
    </main>
  );
}
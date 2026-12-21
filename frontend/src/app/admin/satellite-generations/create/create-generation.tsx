"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { adminApi, api } from "@/lib/api";
import type { Constellation, Source } from "@/types/api";

import GenerationForm, {
  GENERATIONS_PATH,
  INDEPENDENCE_NOTE,
  emptyGenerationForm,
  formToPayload,
} from "../generation-form";

export default function CreateSatelliteGeneration({
  initialConstellationId = "",
}: {
  initialConstellationId?: string;
}) {
  const [constellations, setConstellations] = useState<Constellation[]>([]);
  const [sources, setSources] = useState<Source[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([adminApi.getConstellations(), adminApi.getSources()])
      .then(([constellationData, sourceData]) => {
        setConstellations(constellationData);
        setSources(sourceData);
      })
      .catch((err: unknown) =>
        setError(
          err instanceof Error ? err.message : "Failed to load form data"
        )
      )
      .finally(() => setIsLoading(false));
  }, []);

  const knownInitialConstellation = constellations.some(
    (item) => String(item.id) === initialConstellationId
  )
    ? initialConstellationId
    : "";

  return (
    <main className="min-h-screen bg-slate-950 text-slate-100">
      <div className="mx-auto max-w-2xl px-4 py-10 sm:px-6 lg:px-8">
        <Link
          href={GENERATIONS_PATH}
          className="inline-flex items-center text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline mb-6"
        >
          ← Back to satellite generations
        </Link>

        <h2 className="text-2xl font-semibold text-white mb-2">
          Create satellite generation
        </h2>
        <p className="mb-6 text-sm text-slate-400">{INDEPENDENCE_NOTE}</p>

        {isLoading && (
          <p
            aria-live="polite"
            className="rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400"
          >
            Loading...
          </p>
        )}

        {error && (
          <p
            role="alert"
            className="rounded-xl border border-red-900/70 bg-red-950/40 p-6 text-sm text-red-300"
          >
            {error}
          </p>
        )}

        {!isLoading && !error && (
          <GenerationForm
            initialValues={emptyGenerationForm(knownInitialConstellation)}
            constellations={constellations}
            sources={sources}
            submitLabel="Create generation"
            submittingLabel="Creating..."
            resetOnSuccess
            onSubmit={async (values) => {
              const created = await api.createSatelliteGeneration(
                formToPayload(values)
              );
              return `Satellite generation "${created.name}" created.`;
            }}
          />
        )}
      </div>
    </main>
  );
}

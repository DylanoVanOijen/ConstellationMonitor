"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { adminApi, api, ApiError } from "@/lib/api";
import type {
  Constellation,
  SatelliteGeneration,
  Source,
} from "@/types/api";

import GenerationForm, {
  GENERATIONS_PATH,
  INDEPENDENCE_NOTE,
  formToPayload,
  generationToForm,
} from "../generation-form";

export default function EditSatelliteGeneration({
  generationId,
}: {
  generationId: string;
}) {
  const [generation, setGeneration] = useState<SatelliteGeneration | null>(
    null
  );
  const [constellations, setConstellations] = useState<Constellation[]>([]);
  const [sources, setSources] = useState<Source[]>([]);
  const id = Number(generationId);
  const isValidId = Number.isInteger(id) && id > 0;
  const [isLoading, setIsLoading] = useState(isValidId);
  const [loadError, setLoadError] = useState<string | null>(null);
  const error = isValidId ? loadError : "Satellite generation not found";

  useEffect(() => {
    if (!isValidId) {
      return;
    }

    Promise.all([
      adminApi.getSatelliteGeneration(id),
      adminApi.getConstellations(),
      adminApi.getSources(),
    ])
      .then(([generationData, constellationData, sourceData]) => {
        setGeneration(generationData);
        setConstellations(constellationData);
        setSources(sourceData);
      })
      .catch((err: unknown) => {
        if (err instanceof ApiError && err.status === 404) {
          setLoadError("Satellite generation not found");
        } else {
          setLoadError(
            err instanceof Error
              ? err.message
              : "Failed to load satellite generation"
          );
        }
      })
      .finally(() => setIsLoading(false));
  }, [id, isValidId]);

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
          Edit satellite generation
        </h2>
        <p className="mb-6 text-sm text-slate-400">{INDEPENDENCE_NOTE}</p>

        {isLoading && (
          <p
            aria-live="polite"
            className="rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400"
          >
            Loading satellite generation...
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

        {!isLoading && !error && generation && (
          <>
            <p className="mb-6 text-sm text-slate-400">
              Satellites in this generation:{" "}
              <span className="tabular-nums text-slate-200">
                {generation.satellite_count}
              </span>
            </p>
            <GenerationForm
              initialValues={generationToForm(generation)}
              constellations={constellations}
              sources={sources}
              constellationLocked
              submitLabel="Save changes"
              submittingLabel="Saving..."
              onSubmit={async (values) => {
                // constellation_id is immutable and not sent on update.
                // eslint-disable-next-line @typescript-eslint/no-unused-vars
                const { constellation_id, ...update } = formToPayload(values);
                const updated = await api.updateSatelliteGeneration(
                  generation.id,
                  update
                );
                setGeneration(updated);
                return "Satellite generation updated.";
              }}
            />
          </>
        )}
      </div>
    </main>
  );
}

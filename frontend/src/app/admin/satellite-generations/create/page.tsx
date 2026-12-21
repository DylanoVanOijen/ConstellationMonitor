import { Suspense } from "react";

import CreateSatelliteGeneration from "./create-generation";

interface CreateSatelliteGenerationPageProps {
  searchParams: Promise<{ constellation_id?: string | string[] }>;
}

async function CreateSatelliteGenerationRoute({
  searchParams,
}: CreateSatelliteGenerationPageProps) {
  const { constellation_id: constellationId } = await searchParams;
  return (
    <CreateSatelliteGeneration
      initialConstellationId={
        typeof constellationId === "string" ? constellationId : ""
      }
    />
  );
}

export default function CreateSatelliteGenerationPage(
  props: CreateSatelliteGenerationPageProps
) {
  return (
    <Suspense
      fallback={
        <main className="min-h-screen bg-slate-950 text-slate-100">
          <div className="mx-auto max-w-2xl px-4 py-10 sm:px-6 lg:px-8">
            <p className="mt-6 rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400">
              Loading...
            </p>
          </div>
        </main>
      }
    >
      <CreateSatelliteGenerationRoute {...props} />
    </Suspense>
  );
}

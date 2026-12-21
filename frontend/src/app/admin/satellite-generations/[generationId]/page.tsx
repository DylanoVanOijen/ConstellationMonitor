import { Suspense } from "react";

import EditSatelliteGeneration from "./edit-generation";

interface EditSatelliteGenerationPageProps {
  params: Promise<{ generationId: string }>;
}

async function EditSatelliteGenerationRoute({
  params,
}: EditSatelliteGenerationPageProps) {
  const { generationId } = await params;
  return <EditSatelliteGeneration generationId={generationId} />;
}

export default function EditSatelliteGenerationPage(
  props: EditSatelliteGenerationPageProps
) {
  return (
    <Suspense
      fallback={
        <main className="min-h-screen bg-slate-950 text-slate-100">
          <div className="mx-auto max-w-2xl px-4 py-10 sm:px-6 lg:px-8">
            <p className="mt-6 rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400">
              Loading satellite generation...
            </p>
          </div>
        </main>
      }
    >
      <EditSatelliteGenerationRoute {...props} />
    </Suspense>
  );
}

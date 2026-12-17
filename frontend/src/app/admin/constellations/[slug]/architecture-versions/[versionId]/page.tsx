import { Suspense } from "react";

import ArchitectureVersionEdit from "./architecture-version-edit";

interface ArchitectureVersionEditPageProps {
  params: Promise<{ slug: string; versionId: string }>;
}

async function ArchitectureVersionEditRoute({
  params,
}: ArchitectureVersionEditPageProps) {
  const { slug, versionId } = await params;
  return <ArchitectureVersionEdit slug={slug} versionId={Number(versionId)} />;
}

export default function ArchitectureVersionEditPage(
  props: ArchitectureVersionEditPageProps
) {
  return (
    <Suspense
      fallback={
        <main className="min-h-screen bg-slate-950 text-slate-100">
          <div className="mx-auto max-w-2xl px-4 py-10 sm:px-6 lg:px-8">
            <p
              className="mt-6 rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400"
            >
              Loading architecture version...
            </p>
          </div>
        </main>
      }
    >
      <ArchitectureVersionEditRoute {...props} />
    </Suspense>
  );
}
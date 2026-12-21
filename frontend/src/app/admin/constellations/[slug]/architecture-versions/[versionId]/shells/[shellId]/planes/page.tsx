import { Suspense } from "react";

import PlaneList from "./plane-list";

interface PlanesPageProps {
  params: Promise<{ slug: string; versionId: string; shellId: string }>;
}

async function PlanesRoute({ params }: PlanesPageProps) {
  const { slug, versionId, shellId } = await params;
  return (
    <PlaneList
      slug={slug}
      versionId={Number(versionId)}
      shellId={Number(shellId)}
    />
  );
}

export default function PlanesPage(props: PlanesPageProps) {
  return (
    <Suspense
      fallback={
        <main className="min-h-screen bg-slate-950 text-slate-100">
          <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
            <p className="mt-6 rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400">
              Loading orbital planes...
            </p>
          </div>
        </main>
      }
    >
      <PlanesRoute {...props} />
    </Suspense>
  );
}
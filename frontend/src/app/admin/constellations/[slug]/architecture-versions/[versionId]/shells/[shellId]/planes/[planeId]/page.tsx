import { Suspense } from "react";

import PlaneDetailPage from "./plane-detail-page";

interface PlaneDetailPageProps {
  params: Promise<{
    slug: string;
    versionId: string;
    shellId: string;
    planeId: string;
  }>;
}

async function PlaneDetailRoute({ params }: PlaneDetailPageProps) {
  const { slug, versionId, shellId, planeId } = await params;
  return (
    <PlaneDetailPage
      slug={slug}
      versionId={Number(versionId)}
      shellId={Number(shellId)}
      planeId={Number(planeId)}
    />
  );
}

export default function PlaneDetailPageRoute(props: PlaneDetailPageProps) {
  return (
    <Suspense
      fallback={
        <main className="min-h-screen bg-slate-950 text-slate-100">
          <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
            <p className="mt-6 rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400">
              Loading orbital plane...
            </p>
          </div>
        </main>
      }
    >
      <PlaneDetailRoute {...props} />
    </Suspense>
  );
}
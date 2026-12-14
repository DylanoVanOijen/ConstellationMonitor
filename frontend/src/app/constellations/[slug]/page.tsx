import { Suspense } from "react";

import ConstellationDetail from "./constellation-detail";

interface ConstellationDetailPageProps {
  params: Promise<{ slug: string }>;
}

async function ConstellationDetailRoute({
  params,
}: ConstellationDetailPageProps) {
  const { slug } = await params;

  return <ConstellationDetail slug={slug} />;
}

export default function ConstellationDetailPage(
  props: ConstellationDetailPageProps
) {
  return (
    <Suspense
      fallback={
        <main className="min-h-screen bg-slate-950 text-slate-100">
          <p className="mx-auto max-w-4xl px-4 py-10 text-sm text-slate-400">
            Loading constellation...
          </p>
        </main>
      }
    >
      <ConstellationDetailRoute {...props} />
    </Suspense>
  );
}

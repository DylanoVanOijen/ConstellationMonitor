import { Suspense } from "react";

import ArchitectureVersionList from "./architecture-version-list";

interface ArchitectureVersionsPageProps {
  params: Promise<{ slug: string }>;
}

async function ArchitectureVersionsRoute({
  params,
}: ArchitectureVersionsPageProps) {
  const { slug } = await params;
  return <ArchitectureVersionList slug={slug} />;
}

export default function ArchitectureVersionsPage(
  props: ArchitectureVersionsPageProps
) {
  return (
    <Suspense
      fallback={
        <main className="min-h-screen bg-slate-950 text-slate-100">
          <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
            <p
              className="mt-6 rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400"
            >
              Loading architecture versions...
            </p>
          </div>
        </main>
      }
    >
      <ArchitectureVersionsRoute {...props} />
    </Suspense>
  );
}
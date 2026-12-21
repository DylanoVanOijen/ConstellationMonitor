import { Suspense } from "react";

import ShellList from "./shell-list";

interface ShellsPageProps {
  params: Promise<{ slug: string; versionId: string }>;
}

async function ShellsRoute({
  params,
}: ShellsPageProps) {
  const { slug, versionId } = await params;
  return <ShellList slug={slug} versionId={Number(versionId)} />;
}

export default function ShellsPage(props: ShellsPageProps) {
  return (
    <Suspense
      fallback={
        <main className="min-h-screen bg-slate-950 text-slate-100">
          <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
            <p
              className="mt-6 rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400"
            >
              Loading orbital shells...
            </p>
          </div>
        </main>
      }
    >
      <ShellsRoute {...props} />
    </Suspense>
  );
}
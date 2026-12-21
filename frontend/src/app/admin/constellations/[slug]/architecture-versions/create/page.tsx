import { Suspense } from "react";

import CreateArchitectureVersion from "./create-architecture-version";

interface CreateArchitectureVersionPageProps {
  params: Promise<{ slug: string }>;
}

async function CreateArchitectureVersionRoute({
  params,
}: CreateArchitectureVersionPageProps) {
  const { slug } = await params;
  return <CreateArchitectureVersion slug={slug} />;
}

export default function CreateArchitectureVersionPage(
  props: CreateArchitectureVersionPageProps
) {
  return (
    <Suspense
      fallback={
        <main className="min-h-screen bg-slate-950 text-slate-100">
          <div className="mx-auto max-w-2xl px-4 py-10 sm:px-6 lg:px-8">
            <p
              className="mt-6 rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400"
            >
              Loading constellation...
            </p>
          </div>
        </main>
      }
    >
      <CreateArchitectureVersionRoute {...props} />
    </Suspense>
  );
}

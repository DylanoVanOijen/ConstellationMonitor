import Link from "next/link";
import { Suspense } from "react";

import ShellDetailPage from "./shell-detail-page";

interface ShellDetailPageProps {
  params: Promise<{
    slug: string;
    versionId: string;
    shellId: string;
  }>;
}

function parsePositiveInteger(value: string): number | null {
  const parsed = Number(value);
  return Number.isFinite(parsed) && Number.isInteger(parsed) && parsed > 0
    ? parsed
    : null;
}

async function ShellDetailRoute({ params }: ShellDetailPageProps) {
  const { slug, versionId, shellId } = await params;
  const parsedVersionId = parsePositiveInteger(versionId);
  const parsedShellId = parsePositiveInteger(shellId);

  if (!slug || parsedVersionId === null || parsedShellId === null) {
    return (
      <main className="min-h-screen bg-slate-950 text-slate-100">
        <div className="mx-auto max-w-2xl px-4 py-10 sm:px-6 lg:px-8">
          <p
            role="alert"
            className="mt-6 rounded-xl border border-red-900/70 bg-red-950/40 p-6 text-sm text-red-300"
          >
            Invalid constellation, architecture version, or orbital shell ID.
          </p>
          <Link
            href={`/admin/constellations/${slug}/architecture-versions/${versionId}/shells`}
            className="inline-flex items-center mt-4 text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline"
          >
            ← Back to orbital shells
          </Link>
        </div>
      </main>
    );
  }

  return (
    <ShellDetailPage
      slug={slug}
      versionId={parsedVersionId}
      shellId={parsedShellId}
    />
  );
}

export default function ShellDetailPageRoute(props: ShellDetailPageProps) {
  return (
    <Suspense
      fallback={
        <main className="min-h-screen bg-slate-950 text-slate-100">
          <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
            <p className="mt-6 rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400">
              Loading orbital shell...
            </p>
          </div>
        </main>
      }
    >
      <ShellDetailRoute {...props} />
    </Suspense>
  );
}
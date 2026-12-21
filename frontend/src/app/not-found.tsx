import Link from "next/link";

// Replaces the built-in 404 page, which renders inline style attributes and
// an inline <style> element that a strict `style-src 'self'` CSP blocks.
export default function NotFound() {
  return (
    <main className="flex min-h-screen flex-1 items-center justify-center bg-slate-950 px-4 text-slate-100">
      <div className="max-w-md text-center">
        <p className="text-sm font-medium uppercase tracking-[0.2em] text-cyan-400">
          404
        </p>
        <h1 className="mt-3 text-3xl font-semibold tracking-tight">
          Page not found
        </h1>
        <p className="mt-3 text-sm leading-6 text-slate-400">
          The page you requested does not exist.
        </p>
        <Link
          href="/"
          className="mt-6 inline-block rounded-lg border border-slate-700 px-4 py-2 text-sm text-cyan-300 hover:border-cyan-400"
        >
          Back to the dashboard
        </Link>
      </div>
    </main>
  );
}

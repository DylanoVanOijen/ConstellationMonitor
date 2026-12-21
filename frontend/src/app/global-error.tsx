"use client";

import "./globals.css";

// Replaces the built-in global error page, which renders inline style
// attributes that a strict `style-src 'self'` CSP blocks. It replaces the
// root layout when active, so it renders its own <html> and <body>.
export default function GlobalError({
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="flex min-h-full flex-col">
        <title>Error | Constellation Monitor</title>
        <main className="flex min-h-screen flex-1 items-center justify-center bg-slate-950 px-4 text-slate-100">
          <div className="max-w-md text-center">
            <h1 className="text-3xl font-semibold tracking-tight">
              Something went wrong
            </h1>
            <p className="mt-3 text-sm leading-6 text-slate-400">
              An unexpected error occurred. Please try again.
            </p>
            <button
              type="button"
              onClick={() => reset()}
              className="mt-6 rounded-lg border border-slate-700 px-4 py-2 text-sm text-cyan-300 hover:border-cyan-400"
            >
              Try again
            </button>
          </div>
        </main>
      </body>
    </html>
  );
}

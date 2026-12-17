"use client";

import Link from "next/link";

export default function AdminLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const navItems = [
    { href: "/admin/constellations", label: "Constellations" },
    { href: "/admin/architecture-versions", label: "Architecture Versions" },
    { href: "/admin/orbital-shells", label: "Orbital Shells" },
    { href: "/admin/orbital-planes", label: "Orbital Planes" },
  ];

  return (
    <div className="flex flex-col flex-1 bg-slate-950 text-slate-100 min-h-0">
      <header className="border-b border-slate-800 bg-slate-900/80 px-6 py-4">
        <h1 className="text-xl font-semibold text-cyan-300">
          Constellation Monitor — Admin
        </h1>
        <p className="text-xs text-slate-500 mt-1">Beheeromgeving</p>
      </header>
      <div className="flex flex-1 overflow-hidden min-h-0">
        <aside className="w-64 bg-slate-900 border-r border-slate-800 flex-shrink-0">
          <nav className="p-4 space-y-1">
            {navItems.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className="flex items-center px-3 py-2 text-sm rounded-md transition-colors text-slate-400 hover:text-slate-200 hover:bg-slate-800"
              >
                {item.label}
              </Link>
            ))}
          </nav>
          <div className="mt-8 p-4 text-xs text-slate-500 border-t border-slate-800">
            Fase 3.3D.2 — Basis adminomgeving
          </div>
        </aside>
        <main className="flex-1 overflow-y-auto p-8 min-h-0">{children}</main>
      </div>
    </div>
  );
}
"use client";

import { Suspense } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { ADMIN_LOGIN_PATH } from "@/lib/admin-redirect";

import {
  AdminSessionGate,
  AdminSessionProvider,
  AdminUserMenu,
} from "./admin-session";

export default function AdminLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  // usePathname() is request data; with Cache Components it must be read
  // inside a Suspense boundary. The fallback shows no admin content.
  return (
    <Suspense
      fallback={
        <div className="flex flex-1 items-center justify-center bg-slate-950 p-8">
          <p className="text-sm text-slate-400">Laden…</p>
        </div>
      }
    >
      <AdminFrame>{children}</AdminFrame>
    </Suspense>
  );
}

function AdminFrame({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();

  return (
    <AdminSessionProvider>
      {pathname === ADMIN_LOGIN_PATH ? (
        <div className="flex flex-col flex-1 bg-slate-950 text-slate-100 min-h-0">
          {children}
        </div>
      ) : (
        <AdminSessionGate>
          <AdminShell>{children}</AdminShell>
        </AdminSessionGate>
      )}
    </AdminSessionProvider>
  );
}

function AdminShell({ children }: { children: React.ReactNode }) {
  const navItems = [
    { href: "/admin/constellations", label: "Constellations" },
    { href: "/admin/architecture-versions", label: "Architecture Versions" },
    { href: "/admin/orbital-shells", label: "Orbital Shells" },
    { href: "/admin/orbital-planes", label: "Orbital Planes" },
    { href: "/admin/satellite-generations", label: "Satellite Generations" },
  ];

  return (
    <div className="flex flex-col flex-1 bg-slate-950 text-slate-100 min-h-0">
      <header className="flex items-center justify-between border-b border-slate-800 bg-slate-900/80 px-6 py-4">
        <div>
          <h1 className="text-xl font-semibold text-cyan-300">
            Constellation Monitor — Admin
          </h1>
          <p className="text-xs text-slate-500 mt-1">Beheeromgeving</p>
        </div>
        <AdminUserMenu />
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
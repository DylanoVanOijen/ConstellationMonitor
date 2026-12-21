import { Suspense } from "react";

import LoginForm from "./login-form";

export const metadata = {
  title: "Inloggen — Constellation Monitor Admin",
};

export default function AdminLoginPage() {
  return (
    <div className="flex flex-1 items-center justify-center p-8">
      <Suspense
        fallback={<p className="text-sm text-slate-400">Laden…</p>}
      >
        <LoginForm />
      </Suspense>
    </div>
  );
}

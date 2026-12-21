"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";

import { ApiError, api } from "@/lib/api";
import { getSafeAdminRedirect } from "@/lib/admin-redirect";

import { useAdminSession } from "../admin-session";

const MAX_EMAIL_LENGTH = 254;
const MAX_PASSWORD_LENGTH = 1024;

export const INVALID_CREDENTIALS_MESSAGE =
  "Onjuist e-mailadres of wachtwoord.";

interface FieldErrors {
  email?: string;
  password?: string;
}

function validate(email: string, password: string): FieldErrors {
  const errors: FieldErrors = {};
  if (!email) {
    errors.email = "Vul je e-mailadres in.";
  } else if (email.length > MAX_EMAIL_LENGTH || !/^[^@\s]+@[^@\s]+$/.test(email)) {
    errors.email = "Vul een geldig e-mailadres in.";
  }
  if (!password) {
    errors.password = "Vul je wachtwoord in.";
  } else if (password.length > MAX_PASSWORD_LENGTH) {
    errors.password = `Het wachtwoord mag maximaal ${MAX_PASSWORD_LENGTH} tekens bevatten.`;
  }
  return errors;
}

function describeLoginError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.kind === "network") {
      return "De server is niet bereikbaar. Probeer het later opnieuw.";
    }
    switch (error.status) {
      case 401:
      case 422:
        // Never distinguish unknown accounts from wrong passwords.
        return INVALID_CREDENTIALS_MESSAGE;
      case 429:
        return "Te veel inlogpogingen. Wacht even en probeer het later opnieuw.";
      case 403:
        return "Inloggen vanaf deze locatie is niet toegestaan.";
    }
  }
  return "Inloggen is mislukt. Probeer het opnieuw.";
}

export default function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const destination = getSafeAdminRedirect(searchParams.get("next"));
  const { status, completeLogin } = useAdminSession();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const submitting = useRef(false);

  // Already logged in, or just logged in: continue to the destination.
  useEffect(() => {
    if (status === "authenticated") {
      router.replace(destination);
    }
  }, [status, destination, router]);

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (submitting.current) {
      return;
    }

    const trimmedEmail = email.trim();
    const errors = validate(trimmedEmail, password);
    setFieldErrors(errors);
    setFormError(null);
    if (errors.email || errors.password) {
      return;
    }

    submitting.current = true;
    setIsSubmitting(true);
    try {
      const session = await api.login({
        email: trimmedEmail,
        password,
      });
      setPassword("");
      completeLogin(session);
    } catch (error) {
      setPassword("");
      setFormError(describeLoginError(error));
    } finally {
      submitting.current = false;
      setIsSubmitting(false);
    }
  };

  if (status === "authenticated") {
    return (
      <p role="status" className="text-sm text-slate-400">
        Doorsturen…
      </p>
    );
  }

  return (
    <form
      method="post"
      noValidate
      onSubmit={handleSubmit}
      aria-labelledby="login-title"
      className="w-full max-w-sm space-y-5 rounded-xl border border-slate-800 bg-slate-900/80 p-6"
    >
      <div>
        <h1 id="login-title" className="text-xl font-semibold text-cyan-300">
          Inloggen
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Constellation Monitor — Beheeromgeving
        </p>
      </div>

      {formError && (
        <p
          role="alert"
          className="rounded-md border border-red-800 bg-red-950/60 px-3 py-2 text-sm text-red-200"
        >
          {formError}
        </p>
      )}

      <div>
        <label htmlFor="login-email" className="block text-sm text-slate-300">
          E-mailadres
        </label>
        <input
          id="login-email"
          name="email"
          type="email"
          autoComplete="username"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          disabled={isSubmitting}
          aria-invalid={Boolean(fieldErrors.email)}
          aria-describedby={fieldErrors.email ? "login-email-error" : undefined}
          className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 focus:border-cyan-500 focus:outline-none"
        />
        {fieldErrors.email && (
          <p id="login-email-error" className="mt-1 text-xs text-red-300">
            {fieldErrors.email}
          </p>
        )}
      </div>

      <div>
        <label
          htmlFor="login-password"
          className="block text-sm text-slate-300"
        >
          Wachtwoord
        </label>
        <input
          id="login-password"
          name="password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          disabled={isSubmitting}
          aria-invalid={Boolean(fieldErrors.password)}
          aria-describedby={
            fieldErrors.password ? "login-password-error" : undefined
          }
          className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-3 py-2 text-slate-100 focus:border-cyan-500 focus:outline-none"
        />
        {fieldErrors.password && (
          <p id="login-password-error" className="mt-1 text-xs text-red-300">
            {fieldErrors.password}
          </p>
        )}
      </div>

      <button
        type="submit"
        disabled={isSubmitting}
        className="w-full rounded-md bg-cyan-600 px-4 py-2 text-sm font-medium text-white hover:bg-cyan-500 disabled:opacity-60"
      >
        {isSubmitting ? "Bezig met inloggen…" : "Inloggen"}
      </button>
    </form>
  );
}

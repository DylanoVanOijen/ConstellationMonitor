"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

import { ApiError, api } from "@/lib/api";
import type {
  ArchitectureVersionCreate,
  Constellation,
} from "@/types/api";

interface FormValues {
  name: string;
  valid_from: string;
  valid_until: string;
  notes: string;
}

interface FieldErrors {
  name?: string;
}

function fromDateTimeLocal(value: string): string | null {
  if (!value) return null;
  const date = new Date(value);
  if (isNaN(date.getTime())) return null;
  return date.toISOString();
}

function toDateTimeLocal(iso: string | null): string {
  if (!iso) return "";
  const date = new Date(iso);
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  const hours = String(date.getHours()).padStart(2, "0");
  const minutes = String(date.getMinutes()).padStart(2, "0");
  return `${year}-${month}-${day}T${hours}:${minutes}`;
}

export default function CreateArchitectureVersion({ slug }: { slug: string }) {
  const [constellation, setConstellation] = useState<Constellation | null>(
    null
  );
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [form, setForm] = useState<FormValues>({
    name: "",
    valid_from: "",
    valid_until: "",
    notes: "",
  });
  const [errors, setErrors] = useState<FieldErrors>({});
  const [apiError, setApiError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [success, setSuccess] = useState<string | null>(null);

  useEffect(() => {
    async function loadConstellation() {
      if (!form.name) return; // will be set on handleConstellationSelect
      // Actually we need to load when constellation is selected
    }
    // We'll load constellation in the handler
  }, []);

  const handleChange = (key: keyof FormValues, value: string) => {
    setForm((prev) => ({ ...prev, [key]: value }));

    if (errors[key as keyof FieldErrors]) {
      setErrors((prev) => {
        const next = { ...prev };
        delete next[key as keyof FieldErrors];
        return next;
      });
    }

    if (apiError) {
      setApiError(null);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrors({});
    setApiError(null);
    setSuccess(null);
    setIsSubmitting(true);

    const payload: ArchitectureVersionCreate = {
      name: form.name.trim(),
      valid_from: form.valid_from ? fromDateTimeLocal(form.valid_from) : null,
      valid_until: form.valid_until ? fromDateTimeLocal(form.valid_until) : null,
      notes: form.notes.trim() || null,
    };

    let hasValidationError = false;
    const nextErrors: FieldErrors = {};

    if (!payload.name) {
      nextErrors.name = "Name is required";
      hasValidationError = true;
    }

    if (hasValidationError) {
      setErrors(nextErrors);
      setIsSubmitting(false);
      return;
    }

    try {
      await api.createArchitectureVersion(form.name.trim(), payload);
      setSuccess("Architecture version created successfully.");
      setForm({
        name: "",
        valid_from: "",
        valid_until: "",
        notes: "",
      });
    } catch (err) {
      if (err instanceof ApiError) {
        setApiError(err.message || "Failed to create architecture version");
      } else {
        setApiError("Failed to create architecture version");
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  if (isLoading) {
    return (
      <main className="min-h-screen bg-slate-950 text-slate-100">
        <div className="mx-auto max-w-2xl px-4 py-10 sm:px-6 lg:px-8">
          <p
            aria-live="polite"
            className="mt-6 rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400"
          >
            Loading constellation...
          </p>
        </div>
      </main>
    );
  }

  if (error || !constellation) {
    return (
      <main className="min-h-screen bg-slate-950 text-slate-100">
        <div className="mx-auto max-w-2xl px-4 py-10 sm:px-6 lg:px-8">
          <p
            role="alert"
            className="mt-6 rounded-xl border border-red-900/70 bg-red-950/40 p-6 text-sm text-red-300"
          >
            {error || "Constellation not found"}
          </p>
          <Link
            href="/admin/architecture-versions"
            className="inline-flex items-center mt-4 text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline"
          >
            ← Back to architecture versions
          </Link>
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-slate-950 text-slate-100">
      <div className="mx-auto max-w-2xl px-4 py-10 sm:px-6 lg:px-8">
        <Link
          href="/admin/architecture-versions"
          className="inline-flex items-center text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline mb-6"
        >
          ← Back to architecture versions
        </Link>

        <h2 className="text-2xl font-semibold text-white mb-6">
          Create architecture version
        </h2>

        {success && (
          <p
            role="status"
            className="mb-6 rounded-xl border border-green-900/70 bg-green-950/40 p-6 text-sm text-green-300"
          >
            {success}
          </p>
        )}

        {apiError && (
          <p
            role="alert"
            className="mb-6 rounded-xl border border-red-900/70 bg-red-950/40 p-6 text-sm text-red-300"
          >
            {apiError}
          </p>
        )}

        <form onSubmit={handleSubmit} className="space-y-5">
          <div>
            <label
              htmlFor="name"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              Name <span className="text-red-500">*</span>
            </label>
            <input
              id="name"
              type="text"
              value={form.name}
              onChange={(e) => handleChange("name", e.target.value)}
              disabled={isSubmitting}
              className={`rounded-md border bg-slate-900 px-3 py-2 text-sm text-slate-100 focus:border-cyan-500 focus:outline-none focus:ring-1 focus:ring-cyan-500 disabled:opacity-70 ${
                errors.name ? "border-red-500" : "border-slate-700"
              }`}
            />
            {errors.name && (
              <p className="mt-1 text-xs text-red-400">{errors.name}</p>
            )}
            <p className="mt-1 text-xs text-slate-500">
              New versions are created with &quot;draft&quot; status.
            </p>
          </div>

          <div>
            <label
              htmlFor="valid_from"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              Valid from
            </label>
            <input
              id="valid_from"
              type="datetime-local"
              value={form.valid_from}
              onChange={(e) => handleChange("valid_from", e.target.value)}
              disabled={isSubmitting}
              className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 focus:border-cyan-500 focus:outline-none focus:ring-1 focus:ring-cyan-500 disabled:opacity-70"
            />
          </div>

          <div>
            <label
              htmlFor="valid_until"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              Valid until
            </label>
            <input
              id="valid_until"
              type="datetime-local"
              value={form.valid_until}
              onChange={(e) => handleChange("valid_until", e.target.value)}
              disabled={isSubmitting}
              className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 focus:border-cyan-500 focus:outline-none focus:ring-1 focus:ring-cyan-500 disabled:opacity-70"
            />
          </div>

          <div>
            <label
              htmlFor="notes"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              Notes
            </label>
            <textarea
              id="notes"
              value={form.notes}
              onChange={(e) => handleChange("notes", e.target.value)}
              disabled={isSubmitting}
              rows={3}
              placeholder="Notes about this architecture version"
              className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 focus:border-cyan-500 focus:outline-none focus:ring-1 focus:ring-cyan-500 disabled:opacity-70"
            />
          </div>

          <div className="flex gap-3 pt-4">
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex items-center rounded-md border border-slate-700 bg-slate-900 px-4 py-2 text-sm font-medium text-cyan-300 hover:border-cyan-700 hover:text-cyan-200 transition-colors disabled:opacity-70"
            >
              {isSubmitting ? "Creating..." : "Create version"}
            </button>
            <Link
              href="/admin/architecture-versions"
              className="inline-flex items-center rounded-md border border-slate-700 bg-slate-900 px-4 py-2 text-sm font-medium text-slate-300 hover:border-cyan-700 hover:text-cyan-200 transition-colors"
            >
              Cancel
            </Link>
          </div>
        </form>
      </div>
    </main>
  );
}

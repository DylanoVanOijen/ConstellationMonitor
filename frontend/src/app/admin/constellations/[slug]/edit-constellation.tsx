"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { adminApi, api, ApiError } from "@/lib/api";
import type { Constellation } from "@/types/api";

interface FormValues {
  operator: string;
  description: string;
  website: string;
}

interface FieldErrors {
  operator?: string;
  description?: string;
  website?: string;
}

interface EditConstellationProps {
  slug: string;
}

export default function EditConstellation({
  slug,
}: EditConstellationProps) {
  const [constellation, setConstellation] = useState<Constellation | null>(
    null
  );
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [form, setForm] = useState<FormValues>({
    operator: "",
    description: "",
    website: "",
  });
  const [errors, setErrors] = useState<FieldErrors>({});
  const [apiError, setApiError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [success, setSuccess] = useState<string | null>(null);

  useEffect(() => {
    async function loadConstellation() {
      if (!slug) {
        setError("Invalid constellation slug");
        setIsLoading(false);
        return;
      }

      try {
        const data = await adminApi.getConstellation(slug);
        setConstellation(data);
        setForm({
          operator: data.operator ?? "",
          description: data.description ?? "",
          website: data.website ?? "",
        });
      } catch (err) {
        if (err instanceof ApiError && err.status === 404) {
          setError("Constellation not found");
        } else {
          setError(
            err instanceof Error
              ? err.message
              : "Could not retrieve constellation"
          );
        }
      } finally {
        setIsLoading(false);
      }
    }

    loadConstellation();
  }, [slug]);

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

    if (!constellation) {
      setIsSubmitting(false);
      return;
    }

    const payload: {
      operator?: string | null;
      description?: string | null;
      website?: string | null;
    } = {};

    if (form.operator !== (constellation.operator ?? "")) {
      payload.operator = form.operator.trim() || null;
    }
    if (form.description !== (constellation.description ?? "")) {
      payload.description = form.description.trim() || null;
    }
    if (form.website !== (constellation.website ?? "")) {
      payload.website = form.website.trim() || null;
    }

    const hasChanges = Object.keys(payload).length > 0;
    if (!hasChanges) {
      setSuccess("No changes detected.");
      setIsSubmitting(false);
      return;
    }

    try {
      await api.updateConstellation(slug, payload);
      setSuccess("Constellation updated successfully.");

      const updated = await adminApi.getConstellation(slug);
      setConstellation(updated);
      setForm({
        operator: updated.operator ?? "",
        description: updated.description ?? "",
        website: updated.website ?? "",
      });
    } catch (err) {
      if (err instanceof ApiError) {
        setApiError(err.message || "Failed to update constellation");
      } else {
        setApiError(
          err instanceof Error
            ? err.message
            : "Failed to update constellation"
        );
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
            href="/admin/constellations"
            className="inline-flex items-center mt-4 text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline"
          >
            ← Back to constellations
          </Link>
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-slate-950 text-slate-100">
      <div className="mx-auto max-w-2xl px-4 py-10 sm:px-6 lg:px-8">
        <Link
          href="/admin/constellations"
          className="inline-flex items-center text-sm font-medium text-cyan-300 hover:text-cyan-200 hover:underline mb-6"
        >
          ← Back to constellations
        </Link>

        <h2 className="text-2xl font-semibold text-white mb-6">
          Edit constellation
        </h2>

        <div className="mb-6 rounded-xl border border-slate-800 bg-slate-900/80 p-4">
          <dl className="grid gap-x-4 gap-y-2 text-sm sm:grid-cols-2">
            <div className="col-span-2">
              <dt className="text-xs font-medium uppercase tracking-wider text-slate-500">
                Name
              </dt>
              <dd className="text-slate-100">{constellation.name}</dd>
            </div>
            <div className="col-span-2">
              <dt className="text-xs font-medium uppercase tracking-wider text-slate-500">
                Slug
              </dt>
              <dd className="font-mono text-cyan-300">
                {constellation.slug}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-medium uppercase tracking-wider text-slate-500">
                Category
              </dt>
              <dd className="text-slate-300">
                {constellation.category.name}
              </dd>
            </div>
          </dl>
        </div>

        <p className="mb-4 text-xs font-medium text-slate-500">
          Editable fields: operator, description, website. Name and slug are
          read-only.
        </p>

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
              htmlFor="operator"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              Operator
            </label>
            <input
              id="operator"
              type="text"
              value={form.operator}
              onChange={(e) => handleChange("operator", e.target.value)}
              disabled={isSubmitting}
              placeholder="e.g. SpaceX"
              className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 focus:border-cyan-500 focus:outline-none focus:ring-1 focus:ring-cyan-500 disabled:opacity-70"
            />
            {errors.operator && (
              <p className="mt-1 text-xs text-red-400">{errors.operator}</p>
            )}
          </div>

          <div>
            <label
              htmlFor="description"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              Description
            </label>
            <textarea
              id="description"
              value={form.description}
              onChange={(e) => handleChange("description", e.target.value)}
              disabled={isSubmitting}
              rows={3}
              placeholder="Description of the constellation"
              className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 focus:border-cyan-500 focus:outline-none focus:ring-1 focus:ring-cyan-500 disabled:opacity-70"
            />
            {errors.description && (
              <p className="mt-1 text-xs text-red-400">
                {errors.description}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="website"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              Website
            </label>
            <input
              id="website"
              type="url"
              value={form.website}
              onChange={(e) => handleChange("website", e.target.value)}
              disabled={isSubmitting}
              placeholder="https://example.com"
              className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 focus:border-cyan-500 focus:outline-none focus:ring-1 focus:ring-cyan-500 disabled:opacity-70"
            />
            {errors.website && (
              <p className="mt-1 text-xs text-red-400">{errors.website}</p>
            )}
          </div>

          <div className="flex gap-3 pt-4">
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex items-center rounded-md border border-slate-700 bg-slate-900 px-4 py-2 text-sm font-medium text-cyan-300 hover:border-cyan-700 hover:text-cyan-200 transition-colors disabled:opacity-70"
            >
              {isSubmitting ? "Saving..." : "Save changes"}
            </button>
            <Link
              href="/admin/constellations"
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
"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { ApiError, api } from "@/lib/api";
import type {
  ArchitectureVersion,
  ArchitectureVersionStatus,
  ArchitectureVersionUpdate,
  Constellation,
} from "@/types/api";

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

const VALID_TRANSITIONS: Record<
  ArchitectureVersionStatus,
  ArchitectureVersionStatus[]
> = {
  draft: ["announced", "planned"],
  announced: ["planned", "superseded"],
  planned: ["operational", "superseded"],
  operational: ["superseded"],
  superseded: [],
};

interface FormValues {
  name: string;
  valid_from: string;
  valid_until: string;
  notes: string;
}

interface FieldErrors {
  name?: string;
}

interface ArchitectureVersionEditProps {
  slug: string;
  versionId: number;
}

export default function ArchitectureVersionEdit({
  slug,
  versionId,
}: ArchitectureVersionEditProps) {
  const [constellation, setConstellation] = useState<Constellation | null>(
    null
  );
  const [version, setVersion] = useState<ArchitectureVersion | null>(null);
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
  const [isDraft, setIsDraft] = useState(false);
  const [success, setSuccess] = useState<string | null>(null);

  useEffect(() => {
    async function loadData() {
      if (!slug) {
        setError("Invalid constellation slug");
        setIsLoading(false);
        return;
      }

      try {
        const constellationData = await api.getConstellation(slug);
        setConstellation(constellationData);

        const versionsResponse = await api.getArchitectureVersions(slug);
        const found = versionsResponse.find((v) => v.id === versionId);
        if (found) {
          setVersion(found);
          setIsDraft(found.status === "draft");
          setForm({
            name: found.name,
            valid_from: found.valid_from ? toDateTimeLocal(found.valid_from) : "",
            valid_until: found.valid_until ? toDateTimeLocal(found.valid_until) : "",
            notes: found.notes ?? "",
          });
        } else {
          setError("Architecture version not found");
        }
      } catch (err) {
        if (err instanceof ApiError && err.status === 404) {
          setError("Constellation or architecture version not found");
        } else {
          setError(
            err instanceof Error
              ? err.message
              : "Could not retrieve architecture version"
          );
        }
      } finally {
        setIsLoading(false);
      }
    }

    loadData();
  }, [slug, versionId]);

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

    if (!version) {
      setIsSubmitting(false);
      return;
    }

    const payload: ArchitectureVersionUpdate = {};

    if (form.name !== version.name) {
      payload.name = form.name.trim();
    }
    if (fromDateTimeLocal(form.valid_from) !== (version.valid_from ?? "")) {
      payload.valid_from = form.valid_from ? fromDateTimeLocal(form.valid_from) : null;
    }
    if (
      fromDateTimeLocal(form.valid_until) !== (version.valid_until ?? "")
    ) {
      payload.valid_until = form.valid_until ? fromDateTimeLocal(form.valid_until) : null;
    }
    if (form.notes !== (version.notes ?? "")) {
      payload.notes = form.notes.trim() || null;
    }

    const hasChanges = Object.keys(payload).length > 0;
    if (!hasChanges) {
      setSuccess("No changes detected.");
      setIsSubmitting(false);
      return;
    }

    try {
      await api.updateArchitectureVersion(slug, version.id, payload);
      setSuccess("Architecture version updated successfully.");

      const versionsResponse = await api.getArchitectureVersions(slug);
      const updated = versionsResponse.find((v) => v.id === version.id);
      if (updated) {
        setVersion(updated);
        setForm({
          name: updated.name,
          valid_from: updated.valid_from ? toDateTimeLocal(updated.valid_from) : "",
          valid_until: updated.valid_until ? toDateTimeLocal(updated.valid_until) : "",
          notes: updated.notes ?? "",
        });
        setIsDraft(updated.status === "draft");
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setApiError(err.message || "Failed to update architecture version");
      } else {
        setApiError("Failed to update architecture version");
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
            Loading architecture version...
          </p>
        </div>
      </main>
    );
  }

  if (error || !constellation || !version) {
    return (
      <main className="min-h-screen bg-slate-950 text-slate-100">
        <div className="mx-auto max-w-2xl px-4 py-10 sm:px-6 lg:px-8">
          <p
            role="alert"
            className="mt-6 rounded-xl border border-red-900/70 bg-red-950/40 p-6 text-sm text-red-300"
          >
            {error || "Architecture version not found"}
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
          Architecture version
        </h2>

        <div className="mb-6">
          <p className="text-sm text-amber-400">
            {"Only draft versions can be edited. "}{" "}
          </p>
          {isDraft && (
            <p className="text-sm text-slate-400">
              Version status: {version.status}
            </p>
          )}
          {!isDraft && (
            <p className="text-sm text-amber-400">
              Planes can only be created or modified when the architecture
              version is in &quot;draft&quot; status.
            </p>
          )}
        </div>

        <div className="mb-6 rounded-xl border border-slate-800 bg-slate-900/80 p-4">
          <dl className="grid gap-x-4 gap-y-2 text-sm sm:grid-cols-2">
            <div className="col-span-2">
              <dt className="text-xs font-medium uppercase tracking-wider text-slate-500">
                Constellation
              </dt>
              <dd className="text-slate-100">{constellation.name}</dd>
            </div>
            <div className="col-span-2">
              <dt className="text-xs font-medium uppercase tracking-wider text-slate-500">
                Architecture version
              </dt>
              <dd className="text-slate-100">{version.name}</dd>
            </div>
            <div>
              <dt className="text-xs font-medium uppercase tracking-wider text-slate-500">
                Version status
              </dt>
              <dd className="flex items-center gap-2">
                <span
                  className={`inline-flex items-center rounded-full px-2 py-1 text-xs font-medium ${
                    version.status === "draft"
                      ? "bg-cyan-900/30 text-cyan-300"
                      : version.status === "announced"
                      ? "bg-blue-900/30 text-blue-300"
                      : version.status === "planned"
                      ? "bg-indigo-900/30 text-indigo-300"
                      : version.status === "operational"
                      ? "bg-emerald-900/30 text-emerald-300"
                      : "bg-slate-900/30 text-slate-300"
                  }`}
                >
                  {version.status}
                </span>
              </dd>
            </div>
            <div>
              <dt className="text-xs font-medium uppercase tracking-wider text-slate-500">
                Valid from
              </dt>
              <dd className="text-slate-300">
                {form.valid_from ?? "—"}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-medium uppercase tracking-wider text-slate-500">
                Valid until
              </dt>
              <dd className="text-slate-300">
                {form.valid_until ?? "—"}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-medium uppercase tracking-wider text-slate-500">
                Notes
              </dt>
              <dd className="text-slate-300">{version.notes ?? "—"}</dd>
            </div>
          </dl>
        </div>

        {isDraft ? (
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
                {isSubmitting ? "Saving..." : "Save changes"}
              </button>
              <Link
                href="/admin/architecture-versions"
                className="inline-flex items-center rounded-md border border-slate-700 bg-slate-900 px-4 py-2 text-sm font-medium text-slate-300 hover:border-cyan-700 hover:text-cyan-200 transition-colors"
              >
                Cancel
              </Link>
            </div>
          </form>
        ) : (
          <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-4">
            <p className="text-sm text-amber-400">
              Planes can only be created or modified when the architecture
              version is in &quot;draft&quot; status.
            </p>
          </div>
        )}
      </div>
    </main>
  );
}

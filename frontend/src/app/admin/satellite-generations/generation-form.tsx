"use client";

import Link from "next/link";
import { useState } from "react";

import type {
  Constellation,
  SatelliteGeneration,
  SatelliteGenerationCreate,
  Source,
} from "@/types/api";

export const GENERATIONS_PATH = "/admin/satellite-generations";

export const INDEPENDENCE_NOTE =
  "A satellite generation describes a technical spacecraft series. It is " +
  "independent of architecture versions: a new generation does not imply " +
  "a new orbital architecture, and a new architecture version does not " +
  "imply a new generation.";

export function formatValidity(
  validFrom: string | null,
  validUntil: string | null
): string {
  if (!validFrom && !validUntil) return "—";
  return `${validFrom ?? "?"} – ${validUntil ?? "present"}`;
}

export interface GenerationFormValues {
  constellation_id: string;
  name: string;
  designation: string;
  manufacturer: string;
  description: string;
  valid_from: string;
  valid_until: string;
  source_id: string;
}

interface FieldErrors {
  constellation_id?: string;
  name?: string;
  valid_until?: string;
}

export function emptyGenerationForm(
  constellationId = ""
): GenerationFormValues {
  return {
    constellation_id: constellationId,
    name: "",
    designation: "",
    manufacturer: "",
    description: "",
    valid_from: "",
    valid_until: "",
    source_id: "",
  };
}

export function generationToForm(
  generation: SatelliteGeneration
): GenerationFormValues {
  return {
    constellation_id: String(generation.constellation_id),
    name: generation.name,
    designation: generation.designation ?? "",
    manufacturer: generation.manufacturer ?? "",
    description: generation.description ?? "",
    valid_from: generation.valid_from ?? "",
    valid_until: generation.valid_until ?? "",
    source_id:
      generation.source_id === null ? "" : String(generation.source_id),
  };
}

/** Form values to an API payload (constellation_id included). */
export function formToPayload(
  form: GenerationFormValues
): SatelliteGenerationCreate {
  return {
    constellation_id: Number(form.constellation_id),
    name: form.name.trim(),
    designation: form.designation.trim() || null,
    manufacturer: form.manufacturer.trim() || null,
    description: form.description.trim() || null,
    valid_from: form.valid_from || null,
    valid_until: form.valid_until || null,
    source_id: form.source_id ? Number(form.source_id) : null,
  };
}

function validate(form: GenerationFormValues): FieldErrors {
  const errors: FieldErrors = {};
  if (!form.constellation_id) {
    errors.constellation_id = "Constellation is required";
  }
  if (!form.name.trim()) {
    errors.name = "Name is required";
  }
  // ISO dates (YYYY-MM-DD) compare correctly as strings.
  if (
    form.valid_from &&
    form.valid_until &&
    form.valid_until < form.valid_from
  ) {
    errors.valid_until = "Valid until cannot be earlier than valid from";
  }
  return errors;
}

const inputClass =
  "w-full rounded-md border bg-slate-900 px-3 py-2 text-sm text-slate-100 focus:border-cyan-500 focus:outline-none focus:ring-1 focus:ring-cyan-500 disabled:opacity-70";

function borderClass(hasError: boolean) {
  return hasError ? "border-red-500" : "border-slate-700";
}

interface GenerationFormProps {
  initialValues: GenerationFormValues;
  constellations: Constellation[];
  sources: Source[];
  /** On edit, the constellation is shown but cannot be changed. */
  constellationLocked?: boolean;
  submitLabel: string;
  submittingLabel: string;
  /** Resolves with a success message; throws to show an error. */
  onSubmit: (values: GenerationFormValues) => Promise<string>;
  resetOnSuccess?: boolean;
}

export default function GenerationForm({
  initialValues,
  constellations,
  sources,
  constellationLocked = false,
  submitLabel,
  submittingLabel,
  onSubmit,
  resetOnSuccess = false,
}: GenerationFormProps) {
  const [form, setForm] = useState<GenerationFormValues>(initialValues);
  const [errors, setErrors] = useState<FieldErrors>({});
  const [apiError, setApiError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleChange = (key: keyof GenerationFormValues, value: string) => {
    setForm((prev) => ({ ...prev, [key]: value }));
    setErrors((prev) => {
      if (!(key in prev)) return prev;
      const next = { ...prev };
      delete next[key as keyof FieldErrors];
      return next;
    });
    setApiError(null);
    setSuccess(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setApiError(null);
    setSuccess(null);

    const nextErrors = validate(form);
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) {
      return;
    }

    setIsSubmitting(true);
    try {
      const message = await onSubmit(form);
      setSuccess(message);
      if (resetOnSuccess) {
        setForm(emptyGenerationForm(form.constellation_id));
      }
    } catch (err) {
      setApiError(
        err instanceof Error && err.message
          ? err.message
          : "Failed to save satellite generation"
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const lockedConstellation = constellations.find(
    (item) => String(item.id) === form.constellation_id
  );

  return (
    <>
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

      <form onSubmit={handleSubmit} className="space-y-5" noValidate>
        <div>
          <label
            htmlFor="constellation_id"
            className="block text-sm font-medium text-slate-300 mb-1"
          >
            Constellation <span className="text-red-500">*</span>
          </label>
          {constellationLocked ? (
            <p
              id="constellation_id"
              className="rounded-md border border-slate-800 bg-slate-900/60 px-3 py-2 text-sm text-slate-300"
            >
              {lockedConstellation?.name ?? `#${form.constellation_id}`}
            </p>
          ) : (
            <select
              id="constellation_id"
              value={form.constellation_id}
              onChange={(e) =>
                handleChange("constellation_id", e.target.value)
              }
              disabled={isSubmitting}
              className={`${inputClass} ${borderClass(
                Boolean(errors.constellation_id)
              )}`}
            >
              <option value="">Select a constellation</option>
              {constellations.map((constellation) => (
                <option key={constellation.id} value={constellation.id}>
                  {constellation.name}
                </option>
              ))}
            </select>
          )}
          {errors.constellation_id && (
            <p className="mt-1 text-xs text-red-400">
              {errors.constellation_id}
            </p>
          )}
          {constellationLocked && (
            <p className="mt-1 text-xs text-slate-500">
              The constellation of a generation cannot be changed.
            </p>
          )}
        </div>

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
            maxLength={150}
            value={form.name}
            onChange={(e) => handleChange("name", e.target.value)}
            disabled={isSubmitting}
            className={`${inputClass} ${borderClass(Boolean(errors.name))}`}
          />
          {errors.name && (
            <p className="mt-1 text-xs text-red-400">{errors.name}</p>
          )}
        </div>

        <div className="grid gap-5 sm:grid-cols-2">
          <div>
            <label
              htmlFor="designation"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              Designation
            </label>
            <input
              id="designation"
              type="text"
              maxLength={100}
              value={form.designation}
              onChange={(e) => handleChange("designation", e.target.value)}
              disabled={isSubmitting}
              className={`${inputClass} border-slate-700`}
            />
          </div>
          <div>
            <label
              htmlFor="manufacturer"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              Manufacturer
            </label>
            <input
              id="manufacturer"
              type="text"
              maxLength={200}
              value={form.manufacturer}
              onChange={(e) => handleChange("manufacturer", e.target.value)}
              disabled={isSubmitting}
              className={`${inputClass} border-slate-700`}
            />
          </div>
        </div>

        <div className="grid gap-5 sm:grid-cols-2">
          <div>
            <label
              htmlFor="valid_from"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              Valid from
            </label>
            <input
              id="valid_from"
              type="date"
              value={form.valid_from}
              onChange={(e) => handleChange("valid_from", e.target.value)}
              disabled={isSubmitting}
              className={`${inputClass} border-slate-700`}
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
              type="date"
              value={form.valid_until}
              onChange={(e) => handleChange("valid_until", e.target.value)}
              disabled={isSubmitting}
              className={`${inputClass} ${borderClass(
                Boolean(errors.valid_until)
              )}`}
            />
            {errors.valid_until && (
              <p className="mt-1 text-xs text-red-400">
                {errors.valid_until}
              </p>
            )}
          </div>
        </div>

        <div>
          <label
            htmlFor="source_id"
            className="block text-sm font-medium text-slate-300 mb-1"
          >
            Source
          </label>
          <select
            id="source_id"
            value={form.source_id}
            onChange={(e) => handleChange("source_id", e.target.value)}
            disabled={isSubmitting}
            className={`${inputClass} border-slate-700`}
          >
            <option value="">No source</option>
            {sources.map((source) => (
              <option key={source.id} value={source.id}>
                {source.name}
              </option>
            ))}
          </select>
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
            rows={3}
            value={form.description}
            onChange={(e) => handleChange("description", e.target.value)}
            disabled={isSubmitting}
            className={`${inputClass} border-slate-700`}
          />
        </div>

        <div className="flex gap-3 pt-4">
          <button
            type="submit"
            disabled={isSubmitting}
            className="inline-flex items-center rounded-md border border-slate-700 bg-slate-900 px-4 py-2 text-sm font-medium text-cyan-300 hover:border-cyan-700 hover:text-cyan-200 transition-colors disabled:opacity-70"
          >
            {isSubmitting ? submittingLabel : submitLabel}
          </button>
          <Link
            href={GENERATIONS_PATH}
            className="inline-flex items-center rounded-md border border-slate-700 bg-slate-900 px-4 py-2 text-sm font-medium text-slate-300 hover:border-cyan-700 hover:text-cyan-200 transition-colors"
          >
            Cancel
          </Link>
        </div>
      </form>
    </>
  );
}

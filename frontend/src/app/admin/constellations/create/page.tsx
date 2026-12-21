"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

import { adminApi, api, ApiError } from "@/lib/api";
import type {
  ConstellationCategory,
  ConstellationCreate,
} from "@/types/api";

interface FormValues {
  name: string;
  category_id: number;
  operator: string;
  description: string;
  website: string;
}

interface FieldErrors {
  name?: string;
  category_id?: string;
}

export default function CreateConstellation() {
  const [categories, setCategories] = useState<ConstellationCategory[]>([]);
  const [isLoadingCategories, setIsLoadingCategories] = useState(true);
  const [categoriesError, setCategoriesError] = useState<string | null>(null);

  const [form, setForm] = useState<FormValues>({
    name: "",
    category_id: 0,
    operator: "",
    description: "",
    website: "",
  });
  const [errors, setErrors] = useState<FieldErrors>({});
  const [apiError, setApiError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [success, setSuccess] = useState<string | null>(null);

  useEffect(() => {
    async function loadCategories() {
      try {
        const data = await adminApi.getConstellationCategories();
        setCategories(data);
      } catch (err) {
        setCategoriesError(
          err instanceof Error
            ? err.message
            : "Could not retrieve categories"
        );
      } finally {
        setIsLoadingCategories(false);
      }
    }

    loadCategories();
  }, []);

  const handleChange = (key: keyof FormValues, value: string | number) => {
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

    const payload: ConstellationCreate = {
      name: form.name.trim(),
      category_id: form.category_id,
      operator: form.operator.trim() || null,
      description: form.description.trim() || null,
      website: form.website.trim() || null,
    };

    let hasValidationError = false;
    const nextErrors: FieldErrors = {};

    if (!payload.name) {
      nextErrors.name = "Name is required";
      hasValidationError = true;
    }
    if (!payload.category_id) {
      nextErrors.category_id = "Category is required";
      hasValidationError = true;
    }

    if (hasValidationError) {
      setErrors(nextErrors);
      setIsSubmitting(false);
      return;
    }

    try {
      await api.createConstellation(payload);
      setSuccess("Constellation created successfully.");
      setForm({
        name: "",
        category_id: 0,
        operator: "",
        description: "",
        website: "",
      });
    } catch (err) {
      if (err instanceof ApiError) {
        setApiError(err.message || "Failed to create constellation");
      } else {
        setApiError(
          err instanceof Error
            ? err.message
            : "Failed to create constellation"
        );
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  if (isLoadingCategories) {
    return (
      <main className="min-h-screen bg-slate-950 text-slate-100">
        <div className="mx-auto max-w-2xl px-4 py-10 sm:px-6 lg:px-8">
          <p
            aria-live="polite"
            className="mt-6 rounded-xl border border-slate-800 bg-slate-900/60 p-6 text-sm text-slate-400"
          >
            Loading categories...
          </p>
        </div>
      </main>
    );
  }

  if (categoriesError) {
    return (
      <main className="min-h-screen bg-slate-950 text-slate-100">
        <div className="mx-auto max-w-2xl px-4 py-10 sm:px-6 lg:px-8">
          <p
            role="alert"
            className="mt-6 rounded-xl border border-red-900/70 bg-red-950/40 p-6 text-sm text-red-300"
          >
            {categoriesError}
          </p>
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
          Create constellation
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
          </div>

          <div>
            <label
              htmlFor="category_id"
              className="block text-sm font-medium text-slate-300 mb-1"
            >
              Category <span className="text-red-500">*</span>
            </label>
            <select
              id="category_id"
              value={String(form.category_id)}
              onChange={(e) =>
                handleChange("category_id", Number(e.target.value))
              }
              disabled={isSubmitting}
              className={`rounded-md border bg-slate-900 px-3 py-2 text-sm text-slate-100 focus:border-cyan-500 focus:outline-none focus:ring-1 focus:ring-cyan-500 disabled:opacity-70 ${
                errors.category_id ? "border-red-500" : "border-slate-700"
              }`}
            >
              <option value="">Select a category</option>
              {categories.map((category) => (
                <option key={category.id} value={category.id}>
                  {category.name}
                </option>
              ))}
            </select>
            {errors.category_id && (
              <p className="mt-1 text-xs text-red-400">{errors.category_id}</p>
            )}
          </div>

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
          </div>

          <div className="flex gap-3 pt-4">
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex items-center rounded-md border border-slate-700 bg-slate-900 px-4 py-2 text-sm font-medium text-cyan-300 hover:border-cyan-700 hover:text-cyan-200 transition-colors disabled:opacity-70"
            >
              {isSubmitting ? "Creating..." : "Create constellation"}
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
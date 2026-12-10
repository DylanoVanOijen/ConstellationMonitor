"use client";

import { useEffect, useState } from "react";

interface ConstellationCategory {
  id: number;
  name: string;
  slug: string;
}

interface Constellation {
  id: number;
  name: string;
  slug: string;
  operator: string | null;
  description: string | null;
  category: ConstellationCategory;
}

export default function Home() {
  const [constellations, setConstellations] =
    useState<Constellation[]>([]);

  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadConstellations() {
      try {
        const response = await fetch(
          "http://localhost:8000/api/constellations"
        );

        if (!response.ok) {
          throw new Error("Could not retrieve constellations");
        }

        const data: Constellation[] = await response.json();
        setConstellations(data);
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : "Could not retrieve constellations"
        );
      } finally {
        setIsLoading(false);
      }
    }

    loadConstellations();
  }, []);

  return (
    <main className="min-h-screen p-8">
      <h1 className="text-3xl font-bold">
        Constellation Monitor
      </h1>

      <p className="mt-2 text-gray-500">
        Satellite constellation monitoring platform
      </p>

      <h2 className="mt-8 text-xl font-semibold">
        Available constellations
      </h2>

      {isLoading && (
        <p className="mt-4 text-gray-500">
          Loading constellations...
        </p>
      )}

      {!isLoading && error && (
        <p className="mt-4 text-red-500">{error}</p>
      )}

      {!isLoading && !error && constellations.length === 0 && (
        <p className="mt-4 text-gray-500">
          No constellations available.
        </p>
      )}

      <div className="mt-4 space-y-3">
        {constellations.map((constellation) => (
          <div
            key={constellation.id}
            className="rounded-lg border p-4"
          >
            <h3 className="font-semibold">
              {constellation.name}
            </h3>

            <p>{constellation.category.name}</p>

            <p className="text-sm text-gray-500">
              {constellation.operator ?? "Operator unavailable"}
            </p>

            <p className="mt-2 text-sm">
              {constellation.description ??
                "No description available"}
            </p>
          </div>
        ))}
      </div>
    </main>
  );
}
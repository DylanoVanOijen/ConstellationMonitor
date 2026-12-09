"use client";

import { useEffect, useState } from "react";

interface Constellation {
  id: number;
  name: string;
  operator: string;
  category: string;
}

export default function Home() {
  const [constellations, setConstellations] =
    useState<Constellation[]>([]);

  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch("http://localhost:8000/api/constellations")
      .then((response) => {
        if (!response.ok) {
          throw new Error("Could not retrieve constellations");
        }

        return response.json();
      })
      .then((data) => setConstellations(data))
      .catch((err) => setError(err.message));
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

      {error && <p className="text-red-500">{error}</p>}

      <div className="mt-4 space-y-3">
        {constellations.map((constellation) => (
          <div
            key={constellation.id}
            className="rounded-lg border p-4"
          >
            <h3 className="font-semibold">
              {constellation.name}
            </h3>

            <p>{constellation.category}</p>

            <p className="text-sm text-gray-500">
              {constellation.operator}
            </p>
          </div>
        ))}
      </div>
    </main>
  );
}
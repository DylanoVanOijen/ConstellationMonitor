/**
 * Source-level boundary between the public site and the admin interface
 * (Phase 3.3E.9.2):
 *
 * - Public pages never use adminApi or an /api/admin path.
 * - Public pages never render internal admin notes (Phase 3.3E.9.3).
 * - Admin pages never read through the public GET functions of `api`;
 *   they read through adminApi. (`api` stays allowed in admin pages for
 *   the session functions and for mutations, which keep their CSRF
 *   protection.)
 */
import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";

import { describe, expect, it } from "vitest";

const APP_DIR = join(process.cwd(), "src", "app");

function sourceFiles(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) {
      return sourceFiles(path);
    }
    return /\.tsx?$/.test(entry.name) && !/\.test\.tsx?$/.test(entry.name)
      ? [path]
      : [];
  });
}

const files = sourceFiles(APP_DIR).map((path) => ({
  path: relative(APP_DIR, path),
  source: readFileSync(path, "utf8"),
}));
const adminFiles = files.filter((file) => file.path.startsWith("admin"));
const publicFiles = files.filter((file) => !file.path.startsWith("admin"));

// `api.getX(` or `api\n  .getX(`, except the session check.
const PUBLIC_READ = /\bapi\s*\.\s*get(?!CurrentSession\b)[A-Za-z]+\s*\(/;

describe("API boundaries", () => {
  it("finds the public and admin pages", () => {
    expect(publicFiles.map((file) => file.path)).toEqual(
      expect.arrayContaining([
        "page.tsx",
        join("constellations", "[slug]", "constellation-detail.tsx"),
      ])
    );
    expect(adminFiles.length).toBeGreaterThan(20);
  });

  it.each(publicFiles.map((file) => [file.path, file.source]))(
    "public file %s does not use the admin API",
    (_path, source) => {
      expect(source).not.toMatch(/\badminApi\b/);
      expect(source).not.toContain("/api/admin");
    }
  );

  it.each(publicFiles.map((file) => [file.path, file.source]))(
    "public file %s renders no internal admin notes",
    (_path, source) => {
      // Phase 3.3E.9.3: notes of versions, shells, planes and assignments
      // are admin-only. Public descriptions are allowed.
      expect(source).not.toMatch(/\.notes\b/);
      expect(source).not.toMatch(/>\s*Notes\s*</);
    }
  );

  it.each(adminFiles.map((file) => [file.path, file.source]))(
    "admin file %s does not read through the public API",
    (_path, source) => {
      expect(source).not.toMatch(PUBLIC_READ);
    }
  );

  it("admin pages that read data use adminApi", () => {
    const readers = adminFiles.filter((file) =>
      /\badminApi\s*\.\s*get/.test(file.source)
    );

    expect(readers.length).toBeGreaterThanOrEqual(18);
  });
});

import { describe, expect, it } from "vitest";

import { buildLoginUrl, getSafeAdminRedirect } from "./admin-redirect";

describe("getSafeAdminRedirect", () => {
  it.each([
    ["/admin", "/admin"],
    ["/admin/constellations", "/admin/constellations"],
    [
      "/admin/constellations/starlink/architecture-versions/1?tab=shells#top",
      "/admin/constellations/starlink/architecture-versions/1?tab=shells#top",
    ],
  ])("accepts internal admin destination %s", (candidate, expected) => {
    expect(getSafeAdminRedirect(candidate)).toBe(expected);
  });

  it.each([
    null,
    undefined,
    "",
    "admin/constellations",
    "https://evil.example.com/admin",
    "http://localhost:3000/admin",
    "//evil.example.com/admin",
    "/\\evil.example.com",
    "/admin\\..\\evil",
    "javascript:alert(1)",
    "/",
    "/constellations/starlink",
    "/administrator",
    "/admin/../constellations",
    "/admin/login",
    "/admin/login?next=/admin",
    "/admin/\u0000",
  ])("falls back to /admin for unsafe destination %s", (candidate) => {
    expect(getSafeAdminRedirect(candidate)).toBe("/admin");
  });
});

describe("buildLoginUrl", () => {
  it("encodes the original admin destination", () => {
    expect(buildLoginUrl("/admin/constellations?x=1")).toBe(
      "/admin/login?next=%2Fadmin%2Fconstellations%3Fx%3D1"
    );
  });

  it("omits next for the dashboard and unsafe destinations", () => {
    expect(buildLoginUrl("/admin")).toBe("/admin/login");
    expect(buildLoginUrl("https://evil.example.com")).toBe("/admin/login");
  });
});

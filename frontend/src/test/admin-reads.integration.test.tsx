/**
 * Admin reads with a real admin session (Phase 3.3E.9.2): the admin
 * interface loads its data from /api/admin with the session cookie, and
 * an expired session during a read leads back to the login page.
 *
 * Uses the real AdminLayout, LoginForm and admin pages and the real API
 * client against FakeBackend, which mirrors the backend's /api/admin
 * contract (401 without session, 403 without admin role).
 */
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it } from "vitest";

import AdminLayout from "@/app/admin/layout";
import LoginForm from "@/app/admin/login/login-form";
import ConstellationsList from "@/app/admin/constellations/page";
import CreateConstellation from "@/app/admin/constellations/create/page";

import { ADMIN_EMAIL, ADMIN_PASSWORD, FakeBackend } from "./fake-backend";
import { navigateTo, navigation } from "./navigation";

let backend: FakeBackend;

beforeEach(() => {
  backend = new FakeBackend().install();
  backend.constellations.push({
    id: 1,
    name: "Admin Constellation",
    slug: "admin-constellation",
    operator: null,
    description: null,
    website: null,
    category: { id: 1, name: "Communication", slug: "communication" },
  });
});

async function login() {
  navigateTo("/admin/login");
  const view = render(
    <AdminLayout>
      <LoginForm />
    </AdminLayout>
  );
  await userEvent.type(await screen.findByLabelText("E-mailadres"), ADMIN_EMAIL);
  await userEvent.type(screen.getByLabelText("Wachtwoord"), ADMIN_PASSWORD);
  await userEvent.click(screen.getByRole("button", { name: "Inloggen" }));
  await waitFor(() => expect(navigation.router.replace).toHaveBeenCalled());
  view.unmount();
  navigation.router.replace.mockClear();
}

function adminReads() {
  return backend.calls.filter(
    (call) => call.method === "GET" && call.path.startsWith("/api/admin/")
  );
}

function publicDataReads() {
  return backend.calls.filter(
    (call) =>
      call.method === "GET" &&
      !call.path.startsWith("/api/admin/") &&
      !call.path.startsWith("/api/auth/")
  );
}

it("loads admin pages through /api/admin with the session cookie", async () => {
  await login();

  navigateTo("/admin/constellations");
  const list = render(
    <AdminLayout>
      <ConstellationsList />
    </AdminLayout>
  );
  expect(await screen.findByText("Admin Constellation")).toBeInTheDocument();
  list.unmount();

  navigateTo("/admin/constellations/create");
  render(
    <AdminLayout>
      <CreateConstellation />
    </AdminLayout>
  );
  expect(
    await screen.findByRole("option", { name: "Communication" })
  ).toBeInTheDocument();

  expect(adminReads().map((call) => call.path)).toEqual(
    expect.arrayContaining([
      "/api/admin/constellations",
      "/api/admin/constellation-categories",
    ])
  );
  for (const call of adminReads()) {
    expect(call.credentials).toBe("include");
    expect(call.headers.has("X-CSRF-Token")).toBe(false);
  }
  expect(publicDataReads()).toEqual([]);
});

it("sends an admin back to login when the session expires during a read", async () => {
  await login();
  // The session is still valid for the layout's /api/auth/me check and
  // expires exactly when the page reads from /api/admin.
  backend.beforeHandle = (call) => {
    if (call.path.startsWith("/api/admin/")) {
      backend.expireAllSessions();
    }
  };

  navigateTo("/admin/constellations");
  render(
    <AdminLayout>
      <ConstellationsList />
    </AdminLayout>
  );

  await waitFor(() =>
    expect(navigation.router.replace).toHaveBeenCalledWith(
      "/admin/login?next=%2Fadmin%2Fconstellations"
    )
  );
  expect(screen.queryByText("Admin Constellation")).toBeNull();
  expect(adminReads().map((call) => call.path)).toEqual([
    "/api/admin/constellations",
  ]);
  // The layout re-checked the session after the 401 before redirecting.
  const meChecks = backend.callsTo("GET", "/api/auth/me");
  expect(meChecks.length).toBeGreaterThanOrEqual(2);
  expect(publicDataReads()).toEqual([]);
});

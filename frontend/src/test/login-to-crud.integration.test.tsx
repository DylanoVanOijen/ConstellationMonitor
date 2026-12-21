/**
 * End-to-end flow in the browser layer: protected admin page -> login
 * -> real CRUD form -> session expiry -> login again -> logout.
 *
 * Uses the real AdminLayout, LoginForm and CreateConstellation page and
 * the real API client against FakeBackend, which mirrors the backend's
 * cookie, CSRF and 401/403 contract.
 */
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it } from "vitest";

import AdminLayout from "@/app/admin/layout";
import LoginForm from "@/app/admin/login/login-form";
import CreateConstellation from "@/app/admin/constellations/create/page";

import { ADMIN_EMAIL, ADMIN_PASSWORD, FakeBackend } from "./fake-backend";
import { navigateTo, navigation } from "./navigation";

const CREATE_URL = "/admin/constellations/create";

let backend: FakeBackend;

beforeEach(() => {
  backend = new FakeBackend().install();
});

function lastRedirect(): string {
  const calls = navigation.router.replace.mock.calls;
  return calls[calls.length - 1][0] as string;
}

function renderCreatePage() {
  navigateTo(CREATE_URL);
  return render(
    <AdminLayout>
      <CreateConstellation />
    </AdminLayout>
  );
}

async function loginVia(loginUrl: string) {
  navigateTo(loginUrl);
  const view = render(
    <AdminLayout>
      <LoginForm />
    </AdminLayout>
  );
  await userEvent.type(await screen.findByLabelText("E-mailadres"), ADMIN_EMAIL);
  await userEvent.type(screen.getByLabelText("Wachtwoord"), ADMIN_PASSWORD);
  await userEvent.click(screen.getByRole("button", { name: "Inloggen" }));
  await waitFor(() => expect(navigation.router.replace).toHaveBeenCalled());
  const destination = lastRedirect();
  view.unmount();
  navigation.router.replace.mockClear();
  return destination;
}

async function submitConstellation(name: string) {
  await userEvent.clear(await screen.findByLabelText(/Name/));
  await userEvent.type(screen.getByLabelText(/Name/), name);
  await userEvent.selectOptions(screen.getByLabelText(/Category/), "1");
  await userEvent.click(
    screen.getByRole("button", { name: "Create constellation" })
  );
}

it("protects the admin form, logs in, performs CRUD and handles expiry and logout", async () => {
  // 1. Direct navigation to a protected page without a session.
  let view = renderCreatePage();
  await waitFor(() =>
    expect(navigation.router.replace).toHaveBeenCalledWith(
      "/admin/login?next=%2Fadmin%2Fconstellations%2Fcreate"
    )
  );
  expect(screen.queryByLabelText(/Name/)).toBeNull();
  const loginUrl = lastRedirect();
  view.unmount();
  navigation.router.replace.mockClear();

  // 2. Log in; the user returns to the original destination.
  expect(await loginVia(loginUrl)).toBe(CREATE_URL);

  // 3. The existing CRUD form works again with cookie + CSRF.
  view = renderCreatePage();
  await submitConstellation("Integration Constellation");
  expect(
    await screen.findByText("Constellation created successfully.")
  ).toBeInTheDocument();
  const [create] = backend.callsTo("POST", "/api/constellations");
  expect(create.credentials).toBe("include");
  expect(create.headers.get("X-CSRF-Token")).toBe("csrf-1");
  expect(backend.constellations).toHaveLength(1);

  // 4. The session expires server-side; the next mutation leads back
  //    to the login page for the same form, without a retry loop.
  backend.expireAllSessions();
  await submitConstellation("After Expiry");
  await waitFor(() =>
    expect(navigation.router.replace).toHaveBeenCalledWith(
      "/admin/login?next=%2Fadmin%2Fconstellations%2Fcreate"
    )
  );
  expect(navigation.router.replace).toHaveBeenCalledTimes(1);
  expect(backend.constellations).toHaveLength(1);
  view.unmount();
  navigation.router.replace.mockClear();

  // 5. Log in again and continue.
  expect(await loginVia(loginUrl)).toBe(CREATE_URL);
  view = renderCreatePage();
  await submitConstellation("Second Constellation");
  expect(
    await screen.findByText("Constellation created successfully.")
  ).toBeInTheDocument();
  expect(backend.constellations).toHaveLength(2);
  expect(
    backend.callsTo("POST", "/api/constellations").at(-1)!.headers.get(
      "X-CSRF-Token"
    )
  ).toBe("csrf-2");

  // 6. Logout revokes the session and returns to the login page.
  await userEvent.click(screen.getByRole("button", { name: "Uitloggen" }));
  await waitFor(() =>
    expect(navigation.router.replace).toHaveBeenCalledWith("/admin/login")
  );
  expect(backend.cookie).toBeNull();
  view.unmount();

  // 7. Every CSRF header went to the API origin only.
  for (const call of backend.csrfCalls()) {
    expect(new URL(call.url).origin).toBe("http://localhost:8000");
  }
});

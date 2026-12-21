import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { beforeEach, describe, expect, it } from "vitest";

import { ApiError, api } from "@/lib/api";
import {
  ADMIN_EMAIL,
  ADMIN_PASSWORD,
  FakeBackend,
} from "@/test/fake-backend";
import { navigateTo, navigation } from "@/test/navigation";

import AdminLayout from "./layout";

let backend: FakeBackend;

beforeEach(() => {
  backend = new FakeBackend().install();
});

async function loginAsAdmin(): Promise<void> {
  await api.login({ email: ADMIN_EMAIL, password: ADMIN_PASSWORD });
}

function ProtectedPage() {
  const [message, setMessage] = useState<string | null>(null);

  const mutate = async () => {
    try {
      await api.createConstellation({ name: "X", category_id: 1 });
      setMessage("created");
    } catch (error) {
      setMessage(error instanceof ApiError ? error.message : "error");
    }
  };

  return (
    <div>
      <p>Protected admin content</p>
      <button type="button" onClick={mutate}>
        Mutate
      </button>
      {message && <p data-testid="mutation-result">{message}</p>}
    </div>
  );
}

function renderAdmin(url = "/admin/constellations?page=2") {
  navigateTo(url);
  return render(
    <AdminLayout>
      <ProtectedPage />
    </AdminLayout>
  );
}

describe("admin route protection", () => {
  it("shows a loading state while the session is checked", async () => {
    await loginAsAdmin();

    renderAdmin();

    expect(screen.getByRole("status")).toHaveTextContent(
      "Sessie controleren…"
    );
    expect(screen.queryByText("Protected admin content")).toBeNull();
    expect(
      await screen.findByText("Protected admin content")
    ).toBeInTheDocument();
  });

  it("renders the admin area for a valid session", async () => {
    await loginAsAdmin();

    renderAdmin();

    expect(
      await screen.findByText("Protected admin content")
    ).toBeInTheDocument();
    expect(screen.getByTestId("admin-user-email")).toHaveTextContent(
      ADMIN_EMAIL
    );
    expect(screen.getByRole("link", { name: "Constellations" })).toHaveAttribute(
      "href",
      "/admin/constellations"
    );
    expect(navigation.router.replace).not.toHaveBeenCalled();
  });

  it("redirects to login with the original destination without a session", async () => {
    renderAdmin("/admin/constellations?page=2");

    await waitFor(() =>
      expect(navigation.router.replace).toHaveBeenCalledWith(
        "/admin/login?next=%2Fadmin%2Fconstellations%3Fpage%3D2"
      )
    );
    expect(navigation.router.replace).toHaveBeenCalledTimes(1);
    expect(screen.queryByText("Protected admin content")).toBeNull();
  });

  it("redirects for an expired session", async () => {
    await loginAsAdmin();
    backend.expireAllSessions();

    renderAdmin("/admin");

    await waitFor(() =>
      expect(navigation.router.replace).toHaveBeenCalledWith("/admin/login")
    );
    expect(screen.queryByText("Protected admin content")).toBeNull();
  });

  it("shows a retryable error for network failures instead of guessing", async () => {
    await loginAsAdmin();
    backend.networkDown = true;

    renderAdmin();

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "De server is niet bereikbaar"
    );
    expect(screen.queryByText("Protected admin content")).toBeNull();
    expect(navigation.router.replace).not.toHaveBeenCalled();

    backend.networkDown = false;
    await userEvent.click(
      screen.getByRole("button", { name: "Opnieuw proberen" })
    );

    expect(
      await screen.findByText("Protected admin content")
    ).toBeInTheDocument();
    expect(navigation.router.replace).not.toHaveBeenCalled();
  });

  it("shows a retryable error for unexpected server responses", async () => {
    await loginAsAdmin();
    backend.fetch.mockImplementationOnce(
      async () => new Response("oops", { status: 500 })
    );

    renderAdmin();

    expect(await screen.findByRole("alert")).toHaveTextContent("status 500");
    expect(navigation.router.replace).not.toHaveBeenCalled();
  });

  it("does not redirect away from the login page", async () => {
    navigateTo("/admin/login");

    render(
      <AdminLayout>
        <p>Login page content</p>
      </AdminLayout>
    );

    expect(await screen.findByText("Login page content")).toBeInTheDocument();
    await waitFor(() =>
      expect(backend.callsTo("GET", "/api/auth/me")).toHaveLength(1)
    );
    expect(navigation.router.replace).not.toHaveBeenCalled();
  });
});

describe("expired sessions during mutations", () => {
  it("re-checks the session after a 401 and redirects to login", async () => {
    await loginAsAdmin();
    renderAdmin("/admin/constellations/create");
    await screen.findByText("Protected admin content");

    backend.expireAllSessions();
    await userEvent.click(screen.getByRole("button", { name: "Mutate" }));

    await waitFor(() =>
      expect(navigation.router.replace).toHaveBeenCalledWith(
        "/admin/login?next=%2Fadmin%2Fconstellations%2Fcreate"
      )
    );
    // The protected page is hidden as soon as the session is confirmed gone.
    expect(screen.queryByText("Protected admin content")).toBeNull();
    expect(screen.getByRole("status")).toHaveTextContent(
      "Doorsturen naar de inlogpagina…"
    );
    // Initial check + one verification after the 401; no retry loop.
    expect(backend.callsTo("GET", "/api/auth/me")).toHaveLength(2);
    expect(backend.callsTo("POST", "/api/constellations")).toHaveLength(1);
  });

  it("keeps the session when /me still confirms it after a 401", async () => {
    await loginAsAdmin();
    renderAdmin();
    await screen.findByText("Protected admin content");

    backend.fetch.mockImplementationOnce(
      async () =>
        new Response(JSON.stringify({ detail: "Not authenticated" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        })
    );
    await userEvent.click(screen.getByRole("button", { name: "Mutate" }));

    await waitFor(() =>
      expect(backend.callsTo("GET", "/api/auth/me")).toHaveLength(2)
    );
    expect(screen.getByText("Protected admin content")).toBeInTheDocument();
    expect(navigation.router.replace).not.toHaveBeenCalled();
  });

  it("does not log out on 403 for missing admin rights", async () => {
    backend.role = "editor";
    await loginAsAdmin();
    renderAdmin();
    await screen.findByText("Protected admin content");

    await userEvent.click(screen.getByRole("button", { name: "Mutate" }));

    expect(await screen.findByTestId("mutation-result")).toHaveTextContent(
      "Admin privileges required"
    );
    expect(screen.getByText("Protected admin content")).toBeInTheDocument();
    expect(navigation.router.replace).not.toHaveBeenCalled();
    expect(backend.callsTo("GET", "/api/auth/me")).toHaveLength(1);
  });
});

describe("logout", () => {
  it("revokes the session and returns to the login page", async () => {
    await loginAsAdmin();
    renderAdmin();
    await screen.findByText("Protected admin content");

    await userEvent.click(screen.getByRole("button", { name: "Uitloggen" }));

    await waitFor(() =>
      expect(navigation.router.replace).toHaveBeenCalledWith("/admin/login")
    );
    const [call] = backend.callsTo("POST", "/api/auth/logout");
    expect(call.credentials).toBe("include");
    expect(call.headers.get("X-CSRF-Token")).toBe("csrf-1");
    expect(backend.cookie).toBeNull();
    expect(screen.queryByText("Protected admin content")).toBeNull();
  });

  it("returns to the login page when the session had already expired", async () => {
    await loginAsAdmin();
    renderAdmin();
    await screen.findByText("Protected admin content");
    backend.expireAllSessions();

    await userEvent.click(screen.getByRole("button", { name: "Uitloggen" }));

    await waitFor(() =>
      expect(navigation.router.replace).toHaveBeenCalledWith("/admin/login")
    );
  });

  it("keeps the user informed when logout fails due to the network", async () => {
    await loginAsAdmin();
    renderAdmin();
    await screen.findByText("Protected admin content");
    backend.networkDown = true;

    await userEvent.click(screen.getByRole("button", { name: "Uitloggen" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Uitloggen is mislukt"
    );
    expect(navigation.router.replace).not.toHaveBeenCalled();
  });
});

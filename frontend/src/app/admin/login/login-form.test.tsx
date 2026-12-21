import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";

import { api } from "@/lib/api";
import {
  ADMIN_EMAIL,
  ADMIN_PASSWORD,
  FakeBackend,
} from "@/test/fake-backend";
import { navigateTo, navigation } from "@/test/navigation";

import AdminLayout from "../layout";
import LoginForm, { INVALID_CREDENTIALS_MESSAGE } from "./login-form";

let backend: FakeBackend;

beforeEach(() => {
  backend = new FakeBackend().install();
});

async function renderLogin(url = "/admin/login") {
  navigateTo(url);
  render(
    <AdminLayout>
      <LoginForm />
    </AdminLayout>
  );
  // Wait for the initial (anonymous) session check to settle.
  await waitFor(() =>
    expect(backend.callsTo("GET", "/api/auth/me")).toHaveLength(1)
  );
  return {
    email: screen.getByLabelText("E-mailadres") as HTMLInputElement,
    password: screen.getByLabelText("Wachtwoord") as HTMLInputElement,
    submit: screen.getByRole("button", { name: "Inloggen" }),
  };
}

describe("login form", () => {
  it("validates required fields without contacting the backend", async () => {
    const { submit } = await renderLogin();

    await userEvent.click(submit);

    expect(screen.getByText("Vul je e-mailadres in.")).toBeInTheDocument();
    expect(screen.getByText("Vul je wachtwoord in.")).toBeInTheDocument();
    expect(backend.callsTo("POST", "/api/auth/login")).toHaveLength(0);
  });

  it("validates the email format", async () => {
    const { email, password, submit } = await renderLogin();

    await userEvent.type(email, "not-an-email");
    await userEvent.type(password, "something");
    await userEvent.click(submit);

    expect(
      screen.getByText("Vul een geldig e-mailadres in.")
    ).toBeInTheDocument();
    expect(backend.callsTo("POST", "/api/auth/login")).toHaveLength(0);
  });

  it("logs in and continues to the requested admin page", async () => {
    const { email, password, submit } = await renderLogin(
      "/admin/login?next=%2Fadmin%2Fconstellations%2Fcreate"
    );

    await userEvent.type(email, ` ${ADMIN_EMAIL} `);
    await userEvent.type(password, ADMIN_PASSWORD);
    await userEvent.click(submit);

    await waitFor(() =>
      expect(navigation.router.replace).toHaveBeenCalledWith(
        "/admin/constellations/create"
      )
    );
    const [call] = backend.callsTo("POST", "/api/auth/login");
    expect(call.body).toEqual({ email: ADMIN_EMAIL, password: ADMIN_PASSWORD });
    expect(call.credentials).toBe("include");
    // The session is usable for mutations right away.
    await api.createConstellation({ name: "After login", category_id: 1 });
    expect(
      backend.callsTo("POST", "/api/constellations")[0].headers.get(
        "X-CSRF-Token"
      )
    ).toBe("csrf-1");
  });

  it("goes to the dashboard by default", async () => {
    const { email, password, submit } = await renderLogin();

    await userEvent.type(email, ADMIN_EMAIL);
    await userEvent.type(password, ADMIN_PASSWORD);
    await userEvent.click(submit);

    await waitFor(() =>
      expect(navigation.router.replace).toHaveBeenCalledWith("/admin")
    );
  });

  it.each([
    "https://evil.example.com/admin",
    "//evil.example.com",
    "/admin/login",
    "/constellations/public",
  ])("ignores unsafe redirect destination %s", async (next) => {
    const { email, password, submit } = await renderLogin(
      `/admin/login?next=${encodeURIComponent(next)}`
    );

    await userEvent.type(email, ADMIN_EMAIL);
    await userEvent.type(password, ADMIN_PASSWORD);
    await userEvent.click(submit);

    await waitFor(() =>
      expect(navigation.router.replace).toHaveBeenCalledWith("/admin")
    );
  });

  it("shows one generic message for wrong password and unknown account", async () => {
    const { email, password, submit } = await renderLogin();

    await userEvent.type(email, ADMIN_EMAIL);
    await userEvent.type(password, "wrong password!!");
    await userEvent.click(submit);
    const wrongPassword = (await screen.findByRole("alert")).textContent;

    await userEvent.clear(email);
    await userEvent.type(email, "nobody@example.com");
    await userEvent.type(password, ADMIN_PASSWORD);
    await userEvent.click(submit);
    await waitFor(() =>
      expect(backend.callsTo("POST", "/api/auth/login")).toHaveLength(2)
    );
    const unknownAccount = (await screen.findByRole("alert")).textContent;

    expect(wrongPassword).toBe(INVALID_CREDENTIALS_MESSAGE);
    expect(unknownAccount).toBe(INVALID_CREDENTIALS_MESSAGE);
    expect(password.value).toBe("");
    expect(navigation.router.replace).not.toHaveBeenCalled();
  });

  it("prevents double submission and shows a loading state", async () => {
    let release: (() => void) | undefined;
    const originalHandler = backend.fetch.getMockImplementation()!;
    backend.fetch.mockImplementation(async (input, init) => {
      if (String(input).endsWith("/api/auth/login")) {
        await new Promise<void>((resolve) => {
          release = resolve;
        });
      }
      return originalHandler(input, init);
    });
    const { email, password, submit } = await renderLogin();
    await userEvent.type(email, ADMIN_EMAIL);
    await userEvent.type(password, ADMIN_PASSWORD);

    await userEvent.click(submit);
    const busyButton = screen.getByRole("button", {
      name: "Bezig met inloggen…",
    });
    expect(busyButton).toBeDisabled();
    await userEvent.click(busyButton);
    screen
      .getByRole("button", { name: "Bezig met inloggen…" })
      .closest("form")!
      .requestSubmit();

    release!();
    await waitFor(() =>
      expect(navigation.router.replace).toHaveBeenCalledWith("/admin")
    );
    expect(backend.callsTo("POST", "/api/auth/login")).toHaveLength(1);
  });

  it("reports an unreachable server", async () => {
    const { email, password, submit } = await renderLogin();
    backend.networkDown = true;

    await userEvent.type(email, ADMIN_EMAIL);
    await userEvent.type(password, ADMIN_PASSWORD);
    await userEvent.click(submit);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "De server is niet bereikbaar"
    );
  });

  it("reports rate limiting", async () => {
    const { email, password, submit } = await renderLogin();
    backend.fetch.mockImplementationOnce(
      async () =>
        new Response(
          JSON.stringify({ detail: "Too many login attempts. Try again later." }),
          { status: 429, headers: { "Content-Type": "application/json" } }
        )
    );

    await userEvent.type(email, ADMIN_EMAIL);
    await userEvent.type(password, ADMIN_PASSWORD);
    await userEvent.click(submit);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Te veel inlogpogingen"
    );
  });

  it("never puts the password in the URL", async () => {
    const { email, password, submit } = await renderLogin(
      "/admin/login?next=%2Fadmin%2Fconstellations"
    );

    expect(submit.closest("form")).toHaveAttribute("method", "post");
    await userEvent.type(email, ADMIN_EMAIL);
    await userEvent.type(password, "wrong password!!");
    await userEvent.click(submit);
    await screen.findByRole("alert");

    expect(window.location.href).not.toContain("password");
    expect(window.location.href).not.toContain("wrong");
    for (const call of backend.calls) {
      expect(call.url).not.toContain("wrong");
    }
  });

  it("forwards an already logged-in admin", async () => {
    await api.login({ email: ADMIN_EMAIL, password: ADMIN_PASSWORD });
    navigateTo("/admin/login?next=%2Fadmin%2Forbital-shells");

    render(
      <AdminLayout>
        <LoginForm />
      </AdminLayout>
    );

    await waitFor(() =>
      expect(navigation.router.replace).toHaveBeenCalledWith(
        "/admin/orbital-shells"
      )
    );
  });
});

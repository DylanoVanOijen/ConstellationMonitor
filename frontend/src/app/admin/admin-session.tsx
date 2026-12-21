"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { usePathname, useRouter } from "next/navigation";

import { ApiError, api, clearSessionState, onUnauthorized } from "@/lib/api";
import { ADMIN_LOGIN_PATH, buildLoginUrl } from "@/lib/admin-redirect";
import type { AuthenticatedUser, SessionInfo } from "@/types/api";

export type AdminSessionStatus =
  | "loading"
  | "authenticated"
  | "unauthenticated"
  | "error";

interface AdminSessionValue {
  status: AdminSessionStatus;
  user: AuthenticatedUser | null;
  errorMessage: string | null;
  logoutError: string | null;
  isLoggingOut: boolean;
  retry: () => void;
  completeLogin: (session: SessionInfo) => void;
  logout: () => Promise<void>;
}

const AdminSessionContext = createContext<AdminSessionValue | null>(null);

export function useAdminSession(): AdminSessionValue {
  const value = useContext(AdminSessionContext);
  if (!value) {
    throw new Error("useAdminSession must be used inside AdminSessionProvider");
  }
  return value;
}

function describeSessionError(error: unknown): string {
  if (error instanceof ApiError && error.kind === "network") {
    return "De server is niet bereikbaar. Controleer je verbinding en probeer het opnieuw.";
  }
  if (error instanceof ApiError) {
    return `De sessie kon niet worden gecontroleerd (status ${error.status}). Probeer het opnieuw.`;
  }
  return "De sessie kon niet worden gecontroleerd. Probeer het opnieuw.";
}

function currentLocation(): string {
  return `${window.location.pathname}${window.location.search}`;
}

/**
 * Central admin session state, based on GET /api/auth/me.
 *
 * - 200: authenticated.
 * - 401: unauthenticated; protected pages redirect to the login page.
 * - Network or other errors: "error" with a retry option. They are
 *   never interpreted as a valid or an invalid session.
 *
 * This is a usability layer only. The backend enforces authentication
 * and authorization on every mutation.
 */
export function AdminSessionProvider({
  children,
}: {
  children: React.ReactNode;
}) {
  const router = useRouter();
  const pathname = usePathname();
  const isLoginPage = pathname === ADMIN_LOGIN_PATH;

  const [status, setStatus] = useState<AdminSessionStatus>("loading");
  const [user, setUser] = useState<AuthenticatedUser | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [logoutError, setLogoutError] = useState<string | null>(null);
  const [isLoggingOut, setIsLoggingOut] = useState(false);

  const isVerifying = useRef(false);
  const loggedOut = useRef(false);

  const verifySession = useCallback(() => {
    if (isVerifying.current) {
      return;
    }
    isVerifying.current = true;
    api
      .getCurrentSession()
      .then(
        (session) => {
          setUser(session.user);
          setErrorMessage(null);
          setStatus("authenticated");
        },
        (error: unknown) => {
          if (error instanceof ApiError && error.status === 401) {
            setUser(null);
            setErrorMessage(null);
            setStatus("unauthenticated");
          } else {
            setErrorMessage(describeSessionError(error));
            setStatus("error");
          }
        }
      )
      .finally(() => {
        isVerifying.current = false;
      });
  }, []);

  useEffect(() => {
    // Initial session check when the admin area mounts.
    verifySession();
  }, [verifySession]);

  // A mutation returned 401: confirm with /api/auth/me before treating
  // the session as gone.
  useEffect(() => onUnauthorized(verifySession), [
    verifySession,
  ]);

  // Protected pages without a session go to the login page, keeping the
  // original destination. The login page itself never redirects here,
  // so this cannot loop.
  useEffect(() => {
    if (status !== "unauthenticated" || isLoginPage) {
      return;
    }
    router.replace(
      loggedOut.current ? ADMIN_LOGIN_PATH : buildLoginUrl(currentLocation())
    );
  }, [status, isLoginPage, router]);

  const retry = useCallback(() => {
    setStatus("loading");
    setErrorMessage(null);
    verifySession();
  }, [verifySession]);

  const completeLogin = useCallback((session: SessionInfo) => {
    loggedOut.current = false;
    setUser(session.user);
    setErrorMessage(null);
    setLogoutError(null);
    setStatus("authenticated");
  }, []);

  const logout = useCallback(async () => {
    setIsLoggingOut(true);
    setLogoutError(null);
    try {
      await api.logout();
      loggedOut.current = true;
      clearSessionState();
      setUser(null);
      setStatus("unauthenticated");
    } catch (error) {
      setLogoutError(
        error instanceof ApiError && error.kind === "network"
          ? "Uitloggen is mislukt: de server is niet bereikbaar."
          : "Uitloggen is mislukt. Probeer het opnieuw."
      );
    } finally {
      setIsLoggingOut(false);
    }
  }, []);

  const value = useMemo<AdminSessionValue>(
    () => ({
      status,
      user,
      errorMessage,
      logoutError,
      isLoggingOut,
      retry,
      completeLogin,
      logout,
    }),
    [
      status,
      user,
      errorMessage,
      logoutError,
      isLoggingOut,
      retry,
      completeLogin,
      logout,
    ]
  );

  return (
    <AdminSessionContext.Provider value={value}>
      {children}
    </AdminSessionContext.Provider>
  );
}

function StatusPanel({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex flex-1 items-center justify-center bg-slate-950 p-8 text-slate-100">
      <div className="max-w-md rounded-xl border border-slate-800 bg-slate-900/80 p-6 text-center">
        {children}
      </div>
    </div>
  );
}

/**
 * Renders the admin area only for an authenticated session. Nothing of
 * the protected content is rendered while the session is unknown.
 */
export function AdminSessionGate({ children }: { children: React.ReactNode }) {
  const { status, errorMessage, retry } = useAdminSession();

  if (status === "authenticated") {
    return <>{children}</>;
  }

  if (status === "error") {
    return (
      <StatusPanel>
        <p role="alert" className="text-sm text-red-300">
          {errorMessage}
        </p>
        <button
          type="button"
          onClick={retry}
          className="mt-4 rounded-md bg-cyan-600 px-4 py-2 text-sm font-medium text-white hover:bg-cyan-500"
        >
          Opnieuw proberen
        </button>
      </StatusPanel>
    );
  }

  return (
    <StatusPanel>
      <p role="status" className="text-sm text-slate-400">
        {status === "loading"
          ? "Sessie controleren…"
          : "Doorsturen naar de inlogpagina…"}
      </p>
    </StatusPanel>
  );
}

export function AdminUserMenu() {
  const { user, logout, isLoggingOut, logoutError } = useAdminSession();

  return (
    <div className="flex items-center gap-3 text-sm">
      {user && (
        <span className="text-slate-400" data-testid="admin-user-email">
          {user.email}
        </span>
      )}
      <button
        type="button"
        onClick={() => void logout()}
        disabled={isLoggingOut}
        className="rounded-md border border-slate-700 px-3 py-1.5 text-slate-200 hover:bg-slate-800 disabled:opacity-50"
      >
        {isLoggingOut ? "Uitloggen…" : "Uitloggen"}
      </button>
      {logoutError && (
        <span role="alert" className="text-red-300">
          {logoutError}
        </span>
      )}
    </div>
  );
}

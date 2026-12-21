export const ADMIN_HOME_PATH = "/admin";
export const ADMIN_LOGIN_PATH = "/admin/login";

// A fixed, unrelated origin used only to parse candidate paths. Any
// input that resolves to a different origin is an external URL.
const PARSE_ORIGIN = "http://admin-redirect.invalid";

/**
 * Return a safe internal admin destination for a post-login redirect.
 *
 * Only same-origin paths inside /admin are accepted. Absolute URLs,
 * protocol-relative URLs (//host), backslash tricks, other schemes and
 * the login page itself fall back to the admin dashboard.
 */
export function getSafeAdminRedirect(
  candidate: string | null | undefined
): string {
  if (!candidate || !candidate.startsWith("/") || candidate.startsWith("//")) {
    return ADMIN_HOME_PATH;
  }
  if (/[\\\u0000-\u001f\u007f]/.test(candidate)) {
    return ADMIN_HOME_PATH;
  }

  let url: URL;
  try {
    url = new URL(candidate, PARSE_ORIGIN);
  } catch {
    return ADMIN_HOME_PATH;
  }

  if (url.origin !== PARSE_ORIGIN) {
    return ADMIN_HOME_PATH;
  }

  const isAdminPath =
    url.pathname === ADMIN_HOME_PATH ||
    url.pathname.startsWith(`${ADMIN_HOME_PATH}/`);
  const isLoginPath =
    url.pathname === ADMIN_LOGIN_PATH ||
    url.pathname.startsWith(`${ADMIN_LOGIN_PATH}/`);

  if (!isAdminPath || isLoginPath) {
    return ADMIN_HOME_PATH;
  }

  return `${url.pathname}${url.search}${url.hash}`;
}

/** Build the login URL that returns to `destination` afterwards. */
export function buildLoginUrl(destination: string): string {
  const safeDestination = getSafeAdminRedirect(destination);
  if (safeDestination === ADMIN_HOME_PATH) {
    return ADMIN_LOGIN_PATH;
  }
  return `${ADMIN_LOGIN_PATH}?next=${encodeURIComponent(safeDestination)}`;
}

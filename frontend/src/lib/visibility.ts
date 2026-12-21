import type { ArchitectureVersionStatus } from "@/types/api";

/**
 * Architecture version statuses the public site may show (Phase 3.3E.9.4).
 *
 * The backend already leaves drafts out of every public response
 * (backend/app/visibility.py). The public pages apply the same allowlist
 * as defence in depth, so a draft can never become the default
 * selection even if a response were to contain one. Kept in sync with
 * the backend by backend/tests/test_visibility_policy.py.
 */
export const PUBLIC_ARCHITECTURE_VERSION_STATUSES: readonly ArchitectureVersionStatus[] =
  ["announced", "planned", "operational", "superseded"];

export function isPublicArchitectureVersion(version: {
  status: ArchitectureVersionStatus;
}): boolean {
  return PUBLIC_ARCHITECTURE_VERSION_STATUSES.includes(version.status);
}

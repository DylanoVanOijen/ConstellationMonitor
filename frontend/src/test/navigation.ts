import { vi } from "vitest";

/** Mutable stand-in for next/navigation, used by src/test/setup.tsx. */
export const navigation = {
  pathname: "/admin",
  searchParams: new URLSearchParams(),
  router: {
    replace: vi.fn(),
    push: vi.fn(),
    refresh: vi.fn(),
    back: vi.fn(),
    forward: vi.fn(),
    prefetch: vi.fn(),
  },
};

/** Point the mocked router and window.location at `url`. */
export function navigateTo(url: string): void {
  const parsed = new URL(url, "http://localhost:3000");
  navigation.pathname = parsed.pathname;
  navigation.searchParams = new URLSearchParams(parsed.search);
  window.history.replaceState({}, "", `${parsed.pathname}${parsed.search}`);
}

export function resetNavigation(): void {
  navigateTo("/admin");
  for (const fn of Object.values(navigation.router)) {
    fn.mockReset();
  }
}

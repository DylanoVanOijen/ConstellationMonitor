import { describe, expect, it } from "vitest";

import nextConfig from "../../next.config";
import {
  apiOrigin,
  buildBaselineCsp,
  buildContentSecurityPolicy,
  buildSecurityHeaders,
  securityHeaderOptionsFromEnv,
  type SecurityHeaderOptions,
} from "./security-headers";

const production: SecurityHeaderOptions = {
  apiUrl: "https://api.example.com/",
  isDevelopment: false,
  httpsOnly: true,
  cspMode: "enforce",
};
const development: SecurityHeaderOptions = {
  apiUrl: "http://localhost:8000",
  isDevelopment: true,
  httpsOnly: false,
  cspMode: "enforce",
};

function directives(policy: string): Map<string, string[]> {
  return new Map(
    policy.split("; ").map((part) => {
      const [name, ...values] = part.split(" ");
      return [name, values];
    }),
  );
}

function headerMap(options: SecurityHeaderOptions) {
  return new Map(
    buildSecurityHeaders(options).map(({ key, value }) => [key, value]),
  );
}

describe("production policy", () => {
  const policy = directives(buildContentSecurityPolicy(production));

  it("contains exactly the expected directives", () => {
    expect(Object.fromEntries(policy)).toEqual({
      "default-src": ["'self'"],
      "script-src": ["'self'", "'unsafe-inline'"],
      "script-src-elem": ["'self'", "'unsafe-inline'"],
      "script-src-attr": ["'none'"],
      "style-src": ["'self'"],
      "img-src": ["'self'"],
      "font-src": ["'self'"],
      "connect-src": ["'self'", "https://api.example.com"],
      "object-src": ["'none'"],
      "base-uri": ["'self'"],
      "form-action": ["'self'"],
      "frame-ancestors": ["'none'"],
      "upgrade-insecure-requests": [],
    });
  });

  it("blocks inline event handlers", () => {
    expect(policy.get("script-src-attr")).toEqual(["'none'"]);
  });

  it("allows inline code only for script elements", () => {
    for (const [name, values] of policy) {
      if (values.includes("'unsafe-inline'")) {
        expect(["script-src", "script-src-elem"]).toContain(name);
      }
    }
  });

  it("has no inline styles, eval, wildcards or broad schemes", () => {
    const all = [...policy.values()].flat();
    expect(policy.get("style-src")).toEqual(["'self'"]);
    expect(all).not.toContain("'unsafe-eval'");
    expect(all).not.toContain("'unsafe-hashes'");
    for (const value of all) {
      expect(value).not.toContain("*");
      expect(["data:", "blob:", "http:", "https:", "ws:", "wss:"]).not.toContain(value);
    }
  });

  it("prevents framing, plugins and base/form hijacking", () => {
    expect(policy.get("frame-ancestors")).toEqual(["'none'"]);
    expect(policy.get("object-src")).toEqual(["'none'"]);
    expect(policy.get("base-uri")).toEqual(["'self'"]);
    expect(policy.get("form-action")).toEqual(["'self'"]);
  });
});

describe("development policy", () => {
  const policy = directives(buildContentSecurityPolicy(development));

  it("adds eval and inline styles only in development", () => {
    expect(policy.get("script-src")).toEqual(["'self'", "'unsafe-inline'", "'unsafe-eval'"]);
    expect(policy.get("style-src")).toEqual(["'self'", "'unsafe-inline'"]);
  });

  it("keeps event handlers blocked and eval off script elements", () => {
    expect(policy.get("script-src-attr")).toEqual(["'none'"]);
    expect(policy.get("script-src-elem")).toEqual(["'self'", "'unsafe-inline'"]);
  });

  it("connects only to self and the API, without upgrade over http", () => {
    expect(policy.get("connect-src")).toEqual(["'self'", "http://localhost:8000"]);
    expect(policy.has("upgrade-insecure-requests")).toBe(false);
  });
});

describe("CSP modes", () => {
  it("enforce: full policy enforced, no Report-Only header", () => {
    const headers = headerMap(production);
    expect(headers.get("Content-Security-Policy")).toBe(
      buildContentSecurityPolicy(production),
    );
    expect(headers.has("Content-Security-Policy-Report-Only")).toBe(false);
  });

  it("report-only: baseline enforced, full policy reported", () => {
    const options = { ...production, cspMode: "report-only" as const };
    const headers = headerMap(options);
    expect(headers.get("Content-Security-Policy")).toBe(buildBaselineCsp(options));
    expect(headers.get("Content-Security-Policy-Report-Only")).toBe(
      buildContentSecurityPolicy(options),
    );
    expect(buildBaselineCsp(options)).toBe(
      "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; upgrade-insecure-requests",
    );
  });
});

describe("other security headers", () => {
  it("sends the baseline headers, consistent with frame-ancestors", () => {
    const headers = headerMap(development);
    expect(headers.get("X-Content-Type-Options")).toBe("nosniff");
    expect(headers.get("Referrer-Policy")).toBe("strict-origin-when-cross-origin");
    expect(headers.get("X-Frame-Options")).toBe("DENY");
    expect(headers.get("Cross-Origin-Opener-Policy")).toBe("same-origin");
    expect(headers.get("Permissions-Policy")).toContain("camera=()");
  });

  it("sends HSTS only when HTTPS-only, without includeSubDomains/preload", () => {
    expect(headerMap(production).get("Strict-Transport-Security")).toBe("max-age=31536000");
    expect(headerMap(development).has("Strict-Transport-Security")).toBe(false);
  });
});

describe("configuration", () => {
  it("reads options from the environment, enforcing by default", () => {
    expect(
      securityHeaderOptionsFromEnv({
        NODE_ENV: "production",
        NEXT_PUBLIC_API_URL: "https://api.example.com",
        SECURITY_HTTPS_ONLY: "true",
        SECURITY_CSP_MODE: "Report-Only",
      }),
    ).toEqual({
      apiUrl: "https://api.example.com",
      isDevelopment: false,
      httpsOnly: true,
      cspMode: "report-only",
    });
    expect(securityHeaderOptionsFromEnv({})).toEqual({
      apiUrl: "http://localhost:8000",
      isDevelopment: true,
      httpsOnly: false,
      cspMode: "enforce",
    });
  });

  it("rejects an unknown CSP mode instead of silently weakening", () => {
    expect(() => securityHeaderOptionsFromEnv({ SECURITY_CSP_MODE: "off" })).toThrow(
      /SECURITY_CSP_MODE/,
    );
  });

  it("rejects non-http API URLs", () => {
    expect(() => apiOrigin("javascript:alert(1)")).toThrow();
    expect(() => apiOrigin("not a url")).toThrow();
  });
});

describe("next.config headers()", () => {
  it("applies the same security headers to public and admin routes", async () => {
    const rules = await nextConfig.headers!();
    expect(rules).toHaveLength(1);
    const [rule] = rules;
    // One catch-all rule: "/", "/constellations/[slug]", "/admin/**" alike.
    expect(rule.source).toBe("/:path*");
    expect(rule.headers).toEqual(
      buildSecurityHeaders(securityHeaderOptionsFromEnv(process.env)),
    );
    expect(rule.headers.map((h) => h.key)).toContain("Content-Security-Policy");
  });
});

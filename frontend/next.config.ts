import type { NextConfig } from "next";

import {
  buildSecurityHeaders,
  securityHeaderOptionsFromEnv,
} from "./src/lib/security-headers";

const securityHeaders = buildSecurityHeaders(
  securityHeaderOptionsFromEnv(process.env),
);

const nextConfig: NextConfig = {
  poweredByHeader: false,
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;

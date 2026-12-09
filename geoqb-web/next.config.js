/** @type {import('next').NextConfig} */

// The dashboard runs in one of two modes, decided at build time:
//
//  - Same-origin (NEXT_PUBLIC_API_URL empty, the default): the browser calls
//    /api/* and /openapi.json on the dashboard's OWN origin, and the Next server
//    proxies those to the API server-side. The browser never learns the API's
//    address. This is what the Private Connectivity Layer (PCL) expects: a single
//    tunnelled endpoint, no second port for the client to configure.
//  - Absolute (NEXT_PUBLIC_API_URL set, e.g. http://host:8081): the browser calls
//    the API directly at that URL. Kept for setups that expose the API separately.
//
// GEOQB_API_INTERNAL is the server-side address the Next server proxies to in
// same-origin mode (the compose `api` service in Docker, localhost in dev). It is
// read at build time for the rewrites below and at runtime by the /docs, /redoc
// and /readyz route handlers.
const apiPublic = process.env.NEXT_PUBLIC_API_URL || ''
const apiInternal = process.env.GEOQB_API_INTERNAL || 'http://localhost:8000'

const nextConfig = {
  reactStrictMode: true,
  output: 'standalone',
  env: {
    // Pass the (possibly empty) public API base through to the browser bundle.
    // Empty means same-origin; see src/lib/api.ts.
    NEXT_PUBLIC_API_URL: apiPublic,
  },
  // Keep `next dev` from writing an AGENTS.md with instructions for coding
  // agents into this folder. agentUpgrade: false also turns off the Next.js
  // upgrade reminders of `next dev` and `next build`.
  agentRules: false,
  // The dashboard uses no next/image. Next.js still traces its image library sharp, with
  // builds for several platforms, into the standalone output; leave them out of the image.
  images: { unoptimized: true },
  outputFileTracingExcludes: {
    '*': ['**/node_modules/sharp/**/*', '**/node_modules/@img/**/*', '**/node_modules/@emnapi/**/*'],
  },
  experimental: {
    agentUpgrade: false,
    optimizePackageImports: ['lucide-react'],
  },
  // Same-origin mode only: proxy the browser-facing API paths to the API server-side.
  // With an absolute NEXT_PUBLIC_API_URL the browser talks to the API directly, so
  // these rewrites are not needed and are omitted.
  async rewrites() {
    if (apiPublic) return []
    return [
      { source: '/api/:path*', destination: `${apiInternal}/api/:path*` },
      { source: '/openapi.json', destination: `${apiInternal}/openapi.json` },
    ]
  },
}

module.exports = nextConfig

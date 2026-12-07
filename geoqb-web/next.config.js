/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  output: 'standalone',
  env: {
    NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000',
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
}

module.exports = nextConfig

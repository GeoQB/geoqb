import { NextResponse } from 'next/server'

// Readiness for the single same-origin `web` endpoint (see apps/geoqb/app.yaml).
// The dashboard is only useful once it can also reach the API through its
// server-side proxy, so /readyz reports ready exactly when the API's /health
// answers. PCL's gateway health check targets this path.
//
// The API probe is bounded by a timeout so /readyz always answers within a known
// window — 503 when the API refuses, is unreachable, OR hangs past the timeout.
const API_INTERNAL = process.env.GEOQB_API_INTERNAL || 'http://localhost:8000'
const TIMEOUT_MS = Number(process.env.GEOQB_READYZ_TIMEOUT_MS || 2500)

export async function GET() {
  try {
    const r = await fetch(`${API_INTERNAL}/health`, {
      cache: 'no-store',
      signal: AbortSignal.timeout(TIMEOUT_MS),
    })
    if (!r.ok) {
      return NextResponse.json({ status: 'degraded', api: r.status }, { status: 503 })
    }
    return NextResponse.json({ status: 'ok' })
  } catch (e) {
    const timedOut = e instanceof Error && e.name === 'TimeoutError'
    return NextResponse.json(
      { status: timedOut ? 'api_timeout' : 'api_unreachable' },
      { status: 503 },
    )
  }
}

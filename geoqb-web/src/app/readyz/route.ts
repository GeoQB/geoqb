import { NextResponse } from 'next/server'

// Readiness for the single same-origin `web` endpoint (see apps/geoqb/app.yaml).
// The dashboard is only useful once it can also reach the API through its
// server-side proxy, so /readyz reports ready exactly when the API's /health
// answers. PCL's gateway health check targets this path.
const API_INTERNAL = process.env.GEOQB_API_INTERNAL || 'http://localhost:8000'

export async function GET() {
  try {
    const r = await fetch(`${API_INTERNAL}/health`, { cache: 'no-store' })
    if (!r.ok) {
      return NextResponse.json({ status: 'degraded', api: r.status }, { status: 503 })
    }
    return NextResponse.json({ status: 'ok' })
  } catch {
    return NextResponse.json({ status: 'api_unreachable' }, { status: 503 })
  }
}

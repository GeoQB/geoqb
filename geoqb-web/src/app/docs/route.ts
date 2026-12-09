import { NextResponse } from 'next/server'

// GeoQB's interactive API documentation (Swagger UI) is served by the FastAPI
// backend at `/docs` (only when the backend runs with DEBUG; otherwise it is 404).
//
// Same-origin mode (NEXT_PUBLIC_API_URL empty): proxy the backend's /docs through
// this origin so the browser never sees the API host, preserving the backend's
// actual response (including 404 when docs are disabled). Absolute mode: redirect
// to the API's own /docs on its origin.
const API_PUBLIC = process.env.NEXT_PUBLIC_API_URL || ''
const API_INTERNAL = process.env.GEOQB_API_INTERNAL || 'http://localhost:8000'

export async function GET() {
  if (API_PUBLIC) return NextResponse.redirect(`${API_PUBLIC}/docs`, 307)
  const upstream = await fetch(`${API_INTERNAL}/docs`, {
    headers: { accept: 'text/html' },
    redirect: 'manual',
    cache: 'no-store',
    signal: AbortSignal.timeout(10000),
  })
  const body = await upstream.arrayBuffer()
  return new NextResponse(body, {
    status: upstream.status,
    headers: { 'content-type': upstream.headers.get('content-type') || 'text/html; charset=utf-8' },
  })
}

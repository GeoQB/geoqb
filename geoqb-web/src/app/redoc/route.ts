import { NextResponse } from 'next/server'

// ReDoc — the API's other interactive documentation UI — is served by the FastAPI
// backend at `/redoc` (only when the backend runs with DEBUG; otherwise 404).
//
// Same-origin mode (NEXT_PUBLIC_API_URL empty): proxy the backend's /redoc through
// this origin, preserving its actual response. Absolute mode: redirect to the API's
// own /redoc on its origin.
const API_PUBLIC = process.env.NEXT_PUBLIC_API_URL || ''
const API_INTERNAL = process.env.GEOQB_API_INTERNAL || 'http://localhost:8000'

export async function GET() {
  if (API_PUBLIC) return NextResponse.redirect(`${API_PUBLIC}/redoc`, 307)
  const upstream = await fetch(`${API_INTERNAL}/redoc`, {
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

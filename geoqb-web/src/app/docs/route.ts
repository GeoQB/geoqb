import { NextResponse } from 'next/server'

// GeoQB's interactive API documentation (Swagger UI) is served by the FastAPI
// backend at `${API}/docs`, on the API's own origin — not by this dashboard.
// Visitors still reach for /docs here, so redirect them to the real thing.
//
// The base is the same NEXT_PUBLIC_API_URL the dashboard uses for its API calls
// (see src/lib/api.ts), so the redirect follows the API in dev, Docker and prod.
// NEXT_PUBLIC_* vars are inlined at build time, which is how the rest of the
// dashboard reads this value too.
const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

export function GET() {
  return NextResponse.redirect(`${API_URL}/docs`, 307)
}

import { NextResponse } from 'next/server'

// ReDoc — the API's other interactive documentation UI — is served by the
// FastAPI backend at `${API}/redoc`, on the API's own origin, not by this
// dashboard. Redirect /redoc here to the real thing.
//
// Uses the same NEXT_PUBLIC_API_URL base the dashboard uses for its API calls
// (see src/lib/api.ts), so the redirect follows the API in dev, Docker and prod.
const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

export function GET() {
  return NextResponse.redirect(`${API_URL}/redoc`, 307)
}

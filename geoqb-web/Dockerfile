# Production build of the dashboard (Next.js, standalone output).
#
# The NEXT_PUBLIC_* values are read at build time and end up in the JavaScript that runs
# in the browser. NEXT_PUBLIC_API_URL is the address of the API as the user's browser
# sees it; leave it EMPTY (the default) to run same-origin, where the browser calls
# /api/* on this dashboard's own origin and the Next server proxies to GEOQB_API_INTERNAL
# server-side. Set it to an absolute URL only to expose the API on its own origin.
# Empty tile values fall back to the OpenStreetMap defaults.

FROM node:22-alpine AS builder
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY . .

# Empty = same-origin (browser calls /api/* on this origin; the Next server proxies).
ARG NEXT_PUBLIC_API_URL=
# Server-side target the Next server proxies to in same-origin mode. In compose this
# is the `api` service; baked into the rewrites at build time (see next.config.js).
ARG GEOQB_API_INTERNAL=http://api:8000
ARG NEXT_PUBLIC_TILE_URL=
ARG NEXT_PUBLIC_TILE_ATTRIBUTION=
# Demo-only: pre-fill the login form. Empty by default, so a normal/production
# build ships no credentials; the demo build sets them (demo/docker-compose.yml).
ARG NEXT_PUBLIC_DEMO_EMAIL=
ARG NEXT_PUBLIC_DEMO_PASSWORD=
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL \
    GEOQB_API_INTERNAL=$GEOQB_API_INTERNAL \
    NEXT_PUBLIC_TILE_URL=$NEXT_PUBLIC_TILE_URL \
    NEXT_PUBLIC_TILE_ATTRIBUTION=$NEXT_PUBLIC_TILE_ATTRIBUTION \
    NEXT_PUBLIC_DEMO_EMAIL=$NEXT_PUBLIC_DEMO_EMAIL \
    NEXT_PUBLIC_DEMO_PASSWORD=$NEXT_PUBLIC_DEMO_PASSWORD \
    NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM node:22-alpine AS runner
WORKDIR /app

# Same-origin proxy target for the /docs, /redoc and /readyz route handlers at runtime.
ARG GEOQB_API_INTERNAL=http://api:8000
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    GEOQB_API_INTERNAL=$GEOQB_API_INTERNAL \
    PORT=3000 \
    HOSTNAME=0.0.0.0

RUN addgroup --system --gid 1001 nodejs \
 && adduser --system --uid 1001 nextjs

COPY --from=builder /app/public ./public
COPY --from=builder --chown=nextjs:nodejs /app/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /app/.next/static ./.next/static

USER nextjs
EXPOSE 3000
CMD ["node", "server.js"]

# GeoQB exposure architecture (Private Connectivity Layer)

GeoQB is exposed to a remote customer through the **Private Connectivity Layer
(PCL)** — not through public ports on a relay. The demo runs in Docker on the
host, bound to `127.0.0.1` only. **Both** sides dial *out* to the PCL relay over
SSH: the host connector publishes the app to a relay **loopback** port, and the
customer's PCL client reaches it through the same relay. Nothing of GeoQB is
published on a public port.

> The PCL protocol, identity, keys, transport, gateway and revocation are defined
> and owned by the PCL engineering spec (sect. 20, "GeoQB-Integrationsvertrag").
> That spec is authoritative; this file documents only GeoQB's (App Builder) side
> and how it plugs in.

```mermaid
flowchart LR
  subgraph CUST["Customer device (any network)"]
    B["Browser"]
    C["PCL client<br/>(local key, dynamic loopback port)"]
    B --> C
  end

  subgraph RELAY["PCL relay (public: SSH only)"]
    R["Route on relay loopback<br/>127.0.0.1:Pweb"]
  end

  subgraph HOST["Host - runs the GeoQB demo (behind NAT)"]
    HC["PCL host connector<br/>pcl host-private (dials OUT)"]
    GW["PQ-mTLS gateway<br/>(grant + lease)"]
    WEB["GeoQB web 127.0.0.1:3000<br/>(same-origin)"]
    API["GeoQB api 127.0.0.1:8000"]
    HC --> GW
    GW --> WEB
    WEB -->|server-side proxy, same origin| API
  end

  C -->|outbound PQ-SSH; inner PQ-mTLS| R
  HC -->|outbound PQ-SSH; reverse route| R
```

## How a request flows
1. The customer runs the **PCL client**, which opens a dynamic **loopback** port
   on their machine and dials out to the PCL relay (outbound PQ-SSH, with inner
   PQ-mTLS to the app's gateway).
2. The **PCL host connector** (`pcl host-private`) on the GeoQB host also dials out
   and publishes GeoQB's `web` endpoint to a relay **loopback** port. The relay
   never exposes an app port publicly and never sees app plaintext.
3. The customer opens `http://localhost:<port>` (the PCL client's local port) and
   gets the GeoQB dashboard.
4. Because the dashboard is **same-origin**, the browser's API calls go to
   `/api/v1` on that **same** local port — no second port to configure. The GeoQB
   web server proxies `/api/*`, `/openapi.json`, `/docs`, `/redoc` to the API
   server-side; the browser never learns the API's address.
5. GeoQB then runs its own login and authorization. A working tunnel grants no app
   rights.

## Who owns what

| Concern | Owner |
| --- | --- |
| Identity, device keys, invitation, enrollment | PCL |
| Transport (outbound SSH rendezvous), relay, PQ crypto | PCL |
| PQ-mTLS gateway, grants/leases, revocation | PCL |
| Customer entry point (the PCL client program) | PCL |
| **GeoQB image + same-origin routing** | **GeoQB (App Builder)** |
| **App login / authorization** | **GeoQB (App Builder)** |
| **Health contract (`/readyz`)** | **GeoQB (App Builder)** |

## GeoQB's same-origin contract (what this repo implements)
- `geoqb-web` builds with an **empty** `NEXT_PUBLIC_API_URL` (the default): the
  browser calls `/api/v1` on its own origin. See `geoqb-web/next.config.js` and
  `geoqb-web/src/lib/api.ts`.
- The Next server proxies `/api/*` and `/openapi.json` to `GEOQB_API_INTERNAL`
  (the compose `api` service) server-side; `/docs` and `/redoc` are proxied by
  route handlers, preserving the backend's real response.
- `/readyz` reports ready only when the API answers through the proxy, within a
  bounded timeout.
- `apps/geoqb/app.yaml` is the (candidate) PCL AppDefinition: one `web` endpoint,
  `appAuthentication: required`, health `/readyz`.
- An **absolute** API mode is still available for setups that expose the API on its
  own origin: set `GEOQB_PUBLIC_API_URL` (→ `NEXT_PUBLIC_API_URL`) at build time.

## `demo/relay.sh` is a thin wrapper
It only builds/starts the local same-origin demo (loopback) and hands off to a
provisioned `pcl host-private`. It does **not** open public ports, run SSH, manage
firewalls, set `GatewayPorts`, or handle credentials — PCL owns all of that. If the
PCL host profile/key is not provisioned, the wrapper says so plainly (app up
locally, remote channel not ready) and keeps a local, read-only `diagnose`.

> `http://` on the customer's loopback is local to their machine; the wire between
> client and gateway is PCL's inner PQ-mTLS. GeoQB still requires its own login.

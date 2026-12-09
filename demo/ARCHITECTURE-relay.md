# GeoQB demo exposure via the relay — architecture

The demo runs in Docker on your Mac (`macpro2`), bound to `127.0.0.1` only.
A **reverse SSH tunnel** dialled *out* from the Mac to a public GCP VM
(`intelmac-relay`, `35.207.176.106`) makes it reachable for a remote colleague
(Eric) — without opening a single inbound port on the Mac or your router.

```mermaid
flowchart LR
  subgraph NET["Internet (any network)"]
    E["Eric's browser"]
    PH["Your phone (cellular)"]
  end

  subgraph GCP["GCP VM intelmac-relay 35.207.176.106"]
    FW["VPC firewall<br/>allow tcp 8080, 8081<br/>from 0.0.0.0/0<br/>target tag: geoqb-relay"]
    SSHD["sshd<br/>GatewayPorts yes<br/>listens 0.0.0.0:8080 and :8081"]
  end

  subgraph MAC["macpro2 - runs the demo"]
    SSHC["ssh -R client<br/>demo/relay.sh, dials out via IAP"]
    WEB["web container 127.0.0.1:3000"]
    API["api container 127.0.0.1:8000"]
  end

  E -- "http//IP:8080 dashboard" --> FW
  E -- "http//IP:8081 browser API calls" --> FW
  PH --> FW
  FW --> SSHD
  SSHD -- "reverse tunnel: data rides back down" --> SSHC
  SSHC -- "forward 8080 to localhost:3000" --> WEB
  SSHC -- "forward 8081 to localhost:8000" --> API

  SSHC -. "control: dials OUT to relay:22 over IAP" .-> SSHD
```

## How a request flows

1. Eric opens **`http://35.207.176.106:8080`**. His browser loads the Next.js
   dashboard.
2. The dashboard's API base URL is **baked in at build time**
   (`NEXT_PUBLIC_API_URL = http://35.207.176.106:8081`), so the browser's own
   API calls go to **`:8081`** — *not* to `localhost` (which would be Eric's
   own machine). This is why `demo/relay.sh` sets `GEOQB_PUBLIC_*` before the
   build.
3. Both `:8080` and `:8081` hit the relay. The **VPC firewall** lets those two
   TCP ports through to the VM (rule `geoqb-demo-relay`, source `0.0.0.0/0`,
   matched to the VM by the network tag `geoqb-relay`).
4. On the relay, **sshd** is listening on `0.0.0.0:8080/8081` — it can bind the
   public interface because `GatewayPorts yes` is set. Those listeners exist
   **only while the tunnel is up**.
5. sshd hands the bytes back down the **reverse SSH tunnel** to the ssh client
   on the Mac, which connects to `localhost:3000` (web) / `localhost:8000`
   (api) — the Docker containers.

The tunnel's **control channel is dialled outward** from the Mac to the relay's
SSH (port 22, via GCP IAP). That is why the Mac needs no inbound port and works
behind NAT; only the relay needs open ports.

## What each piece is for

| Piece | Role | Set by |
|---|---|---|
| `GEOQB_PUBLIC_API_URL` / `GEOQB_PUBLIC_WEB_URL` | bake the public URL into the dashboard + CORS | `demo/relay.sh` build step |
| VPC firewall `geoqb-demo-relay` + tag `geoqb-relay` | let `:8080/:8081` reach the VM from the internet | `relay.sh setup-vm` |
| `GatewayPorts yes` on the relay | let sshd bind the **public** interface, not just loopback | `relay.sh setup-vm` |
| reverse tunnel `-R 8080:localhost:3000 -R 8081:localhost:8000` | carry traffic relay → Mac | `relay.sh` (keep/tunnel) |
| `ClientAliveInterval` + `free_remote_ports` | reap dead tunnels so ports don't stay stuck | `relay.sh` |

## Where it can break (and which `doctor` check catches it)

Run **`./demo/relay.sh doctor`** — it measures every hop and prints a verdict:

- **[1]** demo not running on the Mac → `relay.sh build`
- **[2]** no reverse-tunnel process → `relay.sh` (or `keep`) in another terminal
- **[3]** VPC rule missing / VM not tagged → `relay.sh setup-vm`
- **[4-6]** `listen` shows `127.0.0.1` only (GatewayPorts off), or
  `relay->api(tunnel)` ≠ 200 (tunnel not forwarding), or host firewall drops
- **[7]** everything [1]–[6] green but the public port still times out **from
  this Mac** → your Mac's/office network blocks *outbound* 8080/8081. Eric on
  another network is unaffected — confirm from your **phone on cellular**.

> `http://` means the login travels in clear text. That is fine for the public
> demo account (`demo@geoqb.io` / `demodemo`); for anything real, put a domain
> with TLS in front.

# GeoQB Operator

A Kubernetes operator that runs and manages a GeoQB stack — the FastAPI backend
(`geoqb-api`) and the Next.js dashboard (`geoqb-web`) — from a single custom
resource. It is the cluster-native alternative to the docker-compose demo: you
declare a `GeoQB`, and the operator reconciles the Deployments, Services, config
and an optional Ingress, and reports readiness in the resource's status.

It is a standard controller-runtime / Operator-SDK (Kubebuilder v4 layout)
operator. The GKE deploy jobs in `.github/workflows/` and the `terraform/`
directory are unrelated and untouched by this operator.

## What it manages

For a `GeoQB` named `x` in namespace `n` it owns (and garbage-collects):

| Resource | Name | Purpose |
|---|---|---|
| Deployment + Service | `x-api` | FastAPI backend on `:8000`, health `/health` |
| Deployment + Service | `x-web` | Next.js dashboard on `:3000`, health `/` |
| ConfigMap | `x-config` | Non-secret settings (Overpass, CORS, quotas, …) |
| Secret | `x-secret-key` | Generated `SECRET_KEY` (only when you don't supply one) |
| PersistentVolumeClaim | `x-data` | SQLite database (SQLite mode only) |
| Ingress | `x-ingress` | Optional external access |

## Database modes

The custom resource chooses, per `spec.database.type`:

- **`SQLite`** — self-contained, backed by a PersistentVolume. The API is pinned
  to a single replica (one writer) with a `Recreate` rollout. Good for demos and
  small installs.
- **`Postgres`** — the API's `DATABASE_URL` is wired from a Secret you provide,
  so the backend is stateless and can run multiple replicas.

## Install

```bash
# CRD + RBAC + controller manager into namespace geoqb-operator-system
kubectl apply -k config/default
```

The manager image defaults to `geoqb-operator:latest`; build and push your own
with `make docker-build docker-push IMG=<registry>/geoqb-operator:tag` and set it
in `config/manager/kustomization.yaml` (or `kubectl set image`).

## Quickstart (SQLite)

Build and load the application images into the cluster (or set `spec.api.image` /
`spec.web.image` to a registry path), then:

```bash
kubectl apply -f config/samples/geoqb_v1alpha1_geoqb.yaml
kubectl get geoqb
# NAME           PHASE   DB       API   WEB   AGE
# geoqb-sample   Ready   SQLite   1     1     2m
```

## Production (external Postgres + Ingress)

```bash
kubectl create secret generic geoqb-db \
  --from-literal=url='postgresql+psycopg://user:pass@postgres:5432/geoqb'
kubectl apply -f config/samples/geoqb_v1alpha1_geoqb_postgres.yaml
```

## Spec reference

| Field | Description |
|---|---|
| `database.type` | `Postgres` or `SQLite` (required) |
| `database.postgres.urlSecretRef` | Secret key holding the full `DATABASE_URL` |
| `database.sqlite.{size,storageClassName,path}` | PVC size (default `1Gi`), class, and DB file path (default `/data/geoqb.db`) |
| `api.{image,replicas,resources,env,serviceType}` | Backend deployment knobs |
| `web.{image,replicas,resources,env,serviceType}` | Dashboard deployment knobs |
| `ingress.{enabled,className,host,apiHost,tlsSecretName,annotations}` | External access; `apiHost` serves the API on its own host, otherwise it is served under `/api` on `host` |
| `config.secretKeyRef` | Secret key with `SECRET_KEY`; generated and owned if unset |
| `config.{overpassUrls,corsOrigins,freePlanLayerLimit,freePlanQueryLimit,apiBaseUrl,extraEnv}` | Application settings |

> **Dashboard API URL caveat.** `geoqb-web` bakes `NEXT_PUBLIC_API_URL` at image
> build time (see `geoqb-web/Dockerfile`). The operator sets it as a runtime env
> and defaults it from the Ingress, but for the browser bundle to call the right
> API the image must be built with the correct `NEXT_PUBLIC_API_URL`, or
> `config.apiBaseUrl` set to match how the image was built.

## Status

`.status.phase` is `Pending` / `Reconciling` / `Ready` / `Error`; `.status.api`
and `.status.web` report ready/desired replicas; `.status.conditions[type=Ready]`
carries the detail.

## Development

```bash
make test          # go vet + unit and fake-client tests
make build         # build the manager binary
make run           # run against the cluster in ~/.kube/config
make docker-build IMG=<img>
make generate      # regenerate zz_generated.deepcopy.go (controller-gen)
make manifests     # regenerate the CRD and RBAC from the Go markers
```

`api/v1alpha1/zz_generated.deepcopy.go` and `config/crd/bases/geoqb.io_geoqbs.yaml`
are normally produced by `controller-gen`. They are committed and kept in step
with `api/v1alpha1/geoqb_types.go` so the operator builds where `controller-gen`
is not installed; run `make generate manifests` after changing the types, and a
structural-schema test (`TestCRDIsStructural`) guards the CRD.

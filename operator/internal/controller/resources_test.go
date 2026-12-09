package controller

import (
	"testing"

	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"

	geoqbv1alpha1 "github.com/GeoQB/geoqb/operator/api/v1alpha1"
)

func sqliteCR() *geoqbv1alpha1.GeoQB {
	return &geoqbv1alpha1.GeoQB{
		ObjectMeta: metav1.ObjectMeta{Name: "demo", Namespace: "geoqb", UID: "uid-sqlite"},
		Spec: geoqbv1alpha1.GeoQBSpec{
			Database: geoqbv1alpha1.DatabaseSpec{Type: geoqbv1alpha1.DatabaseSQLite},
		},
	}
}

func postgresCR() *geoqbv1alpha1.GeoQB {
	return &geoqbv1alpha1.GeoQB{
		ObjectMeta: metav1.ObjectMeta{Name: "prod", Namespace: "geoqb", UID: "uid-pg"},
		Spec: geoqbv1alpha1.GeoQBSpec{
			Database: geoqbv1alpha1.DatabaseSpec{
				Type: geoqbv1alpha1.DatabasePostgres,
				Postgres: &geoqbv1alpha1.PostgresSpec{
					URLSecretRef: secretKeySelector("geoqb-db", "url"),
				},
			},
		},
	}
}

func TestAPIReplicasPinnedToOneOnSQLite(t *testing.T) {
	g := sqliteCR()
	three := int32(3)
	g.Spec.API.Replicas = &three
	if got := apiReplicas(g); got != 1 {
		t.Fatalf("SQLite API replicas = %d, want 1 (single writer)", got)
	}
	pg := postgresCR()
	pg.Spec.API.Replicas = &three
	if got := apiReplicas(pg); got != 3 {
		t.Fatalf("Postgres API replicas = %d, want 3", got)
	}
}

func TestDatabaseURLEnv(t *testing.T) {
	env := databaseURLEnv(sqliteCR())
	if env.Name != "DATABASE_URL" || env.Value != "sqlite:////data/geoqb.db" {
		t.Fatalf("SQLite DATABASE_URL = %q, want sqlite:////data/geoqb.db", env.Value)
	}
	if env.ValueFrom != nil {
		t.Fatalf("SQLite DATABASE_URL should be a literal, not valueFrom")
	}

	env = databaseURLEnv(postgresCR())
	if env.ValueFrom == nil || env.ValueFrom.SecretKeyRef == nil {
		t.Fatalf("Postgres DATABASE_URL must come from a secret")
	}
	if env.ValueFrom.SecretKeyRef.Name != "geoqb-db" || env.ValueFrom.SecretKeyRef.Key != "url" {
		t.Fatalf("Postgres DATABASE_URL secret ref = %+v", env.ValueFrom.SecretKeyRef)
	}
	if env.Value != "" {
		t.Fatalf("Postgres DATABASE_URL must not have a literal value")
	}
}

func TestWebAPIURL(t *testing.T) {
	g := sqliteCR()
	if got := webAPIURL(g); got != "http://demo-api:80" {
		t.Fatalf("in-cluster web API URL = %q, want http://demo-api:80", got)
	}

	g.Spec.Ingress = geoqbv1alpha1.IngressSpec{Enabled: true, Host: "geoqb.example.com"}
	// Bare origin: the dashboard appends /api/v1 itself, and the ingress routes /api.
	if got := webAPIURL(g); got != "https://geoqb.example.com" {
		t.Fatalf("single-host web API URL = %q", got)
	}

	g.Spec.Ingress.APIHost = "api.geoqb.example.com"
	if got := webAPIURL(g); got != "https://api.geoqb.example.com" {
		t.Fatalf("split-host web API URL = %q", got)
	}

	g.Spec.Config.APIBaseURL = "https://custom.example.com"
	if got := webAPIURL(g); got != "https://custom.example.com" {
		t.Fatalf("explicit web API URL = %q", got)
	}
}

func TestConfigMapDefaults(t *testing.T) {
	cm := buildConfigMap(sqliteCR())
	for _, k := range []string{"REDIS_URL", "TIGERGRAPH_HOST", "TIGERGRAPH_USERNAME", "TIGERGRAPH_PASSWORD"} {
		if _, ok := cm.Data[k]; !ok {
			t.Fatalf("config map missing required-by-settings key %q", k)
		}
	}
	if _, ok := cm.Data["CORS_ORIGINS"]; ok {
		t.Fatalf("no CORS without an ingress host")
	}

	g := sqliteCR()
	g.Spec.Ingress = geoqbv1alpha1.IngressSpec{Enabled: true, Host: "geoqb.example.com"}
	limit := int32(42)
	g.Spec.Config.FreePlanLayerLimit = &limit
	g.Spec.Config.OverpassURLs = []string{"https://overpass.example.com/api"}
	cm = buildConfigMap(g)
	if cm.Data["CORS_ORIGINS"] != `["https://geoqb.example.com"]` {
		t.Fatalf("CORS_ORIGINS = %q", cm.Data["CORS_ORIGINS"])
	}
	if cm.Data["FREE_PLAN_LAYER_LIMIT"] != "42" {
		t.Fatalf("FREE_PLAN_LAYER_LIMIT = %q", cm.Data["FREE_PLAN_LAYER_LIMIT"])
	}
	if cm.Data["OVERPASS_URLS"] != `["https://overpass.example.com/api"]` {
		t.Fatalf("OVERPASS_URLS = %q", cm.Data["OVERPASS_URLS"])
	}
}

func TestBuildIngressSingleHost(t *testing.T) {
	g := sqliteCR()
	g.Spec.Ingress = geoqbv1alpha1.IngressSpec{Enabled: true, Host: "geoqb.example.com", TLSSecretName: "tls"}
	ing := buildIngress(g)
	if len(ing.Spec.Rules) != 1 {
		t.Fatalf("single-host ingress should have 1 rule, got %d", len(ing.Spec.Rules))
	}
	paths := ing.Spec.Rules[0].HTTP.Paths
	if len(paths) != 2 || paths[0].Path != "/api" || paths[1].Path != "/" {
		t.Fatalf("ingress paths = %+v, want /api then /", paths)
	}
	if paths[0].Backend.Service.Name != "demo-api" || paths[1].Backend.Service.Name != "demo-web" {
		t.Fatalf("ingress backends wrong: %+v", paths)
	}
	if len(ing.Spec.TLS) != 1 || ing.Spec.TLS[0].SecretName != "tls" {
		t.Fatalf("ingress TLS missing")
	}
}

func TestPodSecurityContext(t *testing.T) {
	api := buildAPIDeployment(sqliteCR())
	sc := api.Spec.Template.Spec.SecurityContext
	if sc == nil || sc.RunAsUser == nil || *sc.RunAsUser != 1000 ||
		sc.RunAsGroup == nil || *sc.RunAsGroup != 1000 ||
		sc.FSGroup == nil || *sc.FSGroup != 1000 ||
		sc.RunAsNonRoot == nil || !*sc.RunAsNonRoot {
		t.Fatalf("api pod securityContext = %+v, want numeric runAsUser/runAsGroup/fsGroup 1000 + runAsNonRoot", sc)
	}
	csc := api.Spec.Template.Spec.Containers[0].SecurityContext
	if csc == nil || csc.AllowPrivilegeEscalation == nil || *csc.AllowPrivilegeEscalation {
		t.Fatalf("api container must set allowPrivilegeEscalation=false")
	}

	web := buildWebDeployment(sqliteCR())
	wsc := web.Spec.Template.Spec.SecurityContext
	if wsc == nil || wsc.RunAsUser == nil || *wsc.RunAsUser != 1001 || wsc.FSGroup == nil || *wsc.FSGroup != 1001 {
		t.Fatalf("web pod securityContext = %+v, want uid/fsGroup 1001", wsc)
	}
}

func TestConfigChecksumRollsPods(t *testing.T) {
	g := sqliteCR()
	cs := buildAPIDeployment(g).Spec.Template.Annotations["geoqb.io/config-checksum"]
	if cs == "" {
		t.Fatalf("api pod template is missing the config checksum annotation")
	}
	g2 := sqliteCR()
	limit := int32(7)
	g2.Spec.Config.FreePlanLayerLimit = &limit
	if configChecksum(g2) == configChecksum(g) {
		t.Fatalf("config checksum must change when config changes, so pods roll")
	}
}

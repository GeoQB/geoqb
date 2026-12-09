package controller

import (
	"context"
	"os"
	"path/filepath"
	"testing"

	appsv1 "k8s.io/api/apps/v1"
	corev1 "k8s.io/api/core/v1"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/runtime"
	"k8s.io/apimachinery/pkg/types"
	clientgoscheme "k8s.io/client-go/kubernetes/scheme"
	"sigs.k8s.io/controller-runtime/pkg/client"
	"sigs.k8s.io/controller-runtime/pkg/envtest"

	geoqbv1alpha1 "github.com/GeoQB/geoqb/operator/api/v1alpha1"
)

// TestEnvtestReconcile runs the reconciler against a real kube-apiserver (envtest).
// It installs the hand-maintained CRD, so a CRD the API server would reject fails
// here. It is skipped unless the envtest binaries are available
// (KUBEBUILDER_ASSETS, set by `make test` / setup-envtest); CI sets them up.
func TestEnvtestReconcile(t *testing.T) {
	if os.Getenv("KUBEBUILDER_ASSETS") == "" {
		t.Skip("KUBEBUILDER_ASSETS not set; run `make test` (setup-envtest) for the envtest integration")
	}

	testEnv := &envtest.Environment{
		CRDDirectoryPaths:     []string{filepath.Join("..", "..", "config", "crd", "bases")},
		ErrorIfCRDPathMissing: true,
	}
	cfg, err := testEnv.Start()
	if err != nil {
		t.Fatalf("start envtest: %v", err)
	}
	defer func() { _ = testEnv.Stop() }()

	scheme := runtime.NewScheme()
	if err := clientgoscheme.AddToScheme(scheme); err != nil {
		t.Fatal(err)
	}
	if err := geoqbv1alpha1.AddToScheme(scheme); err != nil {
		t.Fatal(err)
	}
	k8s, err := client.New(cfg, client.Options{Scheme: scheme})
	if err != nil {
		t.Fatalf("client: %v", err)
	}
	ctx := context.Background()

	ns := &corev1.Namespace{ObjectMeta: metav1.ObjectMeta{Name: "geoqb"}}
	if err := k8s.Create(ctx, ns); err != nil {
		t.Fatalf("create namespace: %v", err)
	}

	// The CRD (installed by envtest) must accept this CR; a bad schema fails here.
	cr := sqliteCR()
	cr.UID = ""
	cr.ResourceVersion = ""
	if err := k8s.Create(ctx, cr); err != nil {
		t.Fatalf("create GeoQB (CRD rejected it?): %v", err)
	}

	r := &GeoQBReconciler{Client: k8s, Scheme: scheme}
	if _, err := r.Reconcile(ctx, ctrlRequest(cr.Name, cr.Namespace)); err != nil {
		t.Fatalf("reconcile: %v", err)
	}

	api := &appsv1.Deployment{}
	if err := k8s.Get(ctx, types.NamespacedName{Name: "demo-api", Namespace: "geoqb"}, api); err != nil {
		t.Fatalf("api deployment not created on real apiserver: %v", err)
	}
	if *api.Spec.Replicas != 1 {
		t.Errorf("api replicas = %d, want 1", *api.Spec.Replicas)
	}

	got := &geoqbv1alpha1.GeoQB{}
	if err := k8s.Get(ctx, types.NamespacedName{Name: cr.Name, Namespace: cr.Namespace}, got); err != nil {
		t.Fatalf("get CR: %v", err)
	}
	if got.Status.Phase == "" {
		t.Errorf("status phase not persisted through the status subresource")
	}

	// The CRD CEL rule must make the apiserver reject type=Postgres with no block.
	bad := &geoqbv1alpha1.GeoQB{
		ObjectMeta: metav1.ObjectMeta{Name: "bad", Namespace: "geoqb"},
		Spec:       geoqbv1alpha1.GeoQBSpec{Database: geoqbv1alpha1.DatabaseSpec{Type: geoqbv1alpha1.DatabasePostgres}},
	}
	if err := k8s.Create(ctx, bad); err == nil {
		t.Errorf("apiserver should reject Postgres without a postgres block (CEL validation)")
	}
}

package controller

import (
	"context"
	"testing"

	appsv1 "k8s.io/api/apps/v1"
	corev1 "k8s.io/api/core/v1"
	networkingv1 "k8s.io/api/networking/v1"
	apierrors "k8s.io/apimachinery/pkg/api/errors"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/runtime"
	"k8s.io/apimachinery/pkg/types"
	clientgoscheme "k8s.io/client-go/kubernetes/scheme"
	ctrl "sigs.k8s.io/controller-runtime"
	"sigs.k8s.io/controller-runtime/pkg/client"
	"sigs.k8s.io/controller-runtime/pkg/client/fake"

	geoqbv1alpha1 "github.com/GeoQB/geoqb/operator/api/v1alpha1"
)

func secretKeySelector(name, key string) corev1.SecretKeySelector {
	return corev1.SecretKeySelector{
		LocalObjectReference: corev1.LocalObjectReference{Name: name},
		Key:                  key,
	}
}

func testScheme(t *testing.T) *runtime.Scheme {
	t.Helper()
	s := runtime.NewScheme()
	if err := clientgoscheme.AddToScheme(s); err != nil {
		t.Fatal(err)
	}
	if err := geoqbv1alpha1.AddToScheme(s); err != nil {
		t.Fatal(err)
	}
	return s
}

func ctrlRequest(name, ns string) ctrl.Request {
	return ctrl.Request{NamespacedName: types.NamespacedName{Name: name, Namespace: ns}}
}

func reconcile(t *testing.T, cr *geoqbv1alpha1.GeoQB) client.Client {
	t.Helper()
	s := testScheme(t)
	c := fake.NewClientBuilder().WithScheme(s).WithObjects(cr).WithStatusSubresource(cr).Build()
	r := &GeoQBReconciler{Client: c, Scheme: s}
	if _, err := r.Reconcile(context.Background(), ctrlRequest(cr.Name, cr.Namespace)); err != nil {
		t.Fatalf("reconcile: %v", err)
	}
	return c
}

func mustGet(t *testing.T, c client.Client, name, ns string, obj client.Object) {
	t.Helper()
	if err := c.Get(context.Background(), types.NamespacedName{Name: name, Namespace: ns}, obj); err != nil {
		t.Fatalf("expected %T %q to exist: %v", obj, name, err)
	}
}

func mustNotExist(t *testing.T, c client.Client, name, ns string, obj client.Object) {
	t.Helper()
	err := c.Get(context.Background(), types.NamespacedName{Name: name, Namespace: ns}, obj)
	if err == nil {
		t.Fatalf("expected %T %q to NOT exist", obj, name)
	}
	if !apierrors.IsNotFound(err) {
		t.Fatalf("unexpected error getting %q: %v", name, err)
	}
}

func ownedByGeoQB(refs []metav1.OwnerReference) bool {
	for _, ref := range refs {
		if ref.Kind == "GeoQB" && ref.Controller != nil && *ref.Controller {
			return true
		}
	}
	return false
}

func TestReconcileSQLite(t *testing.T) {
	c := reconcile(t, sqliteCR())

	api := &appsv1.Deployment{}
	mustGet(t, c, "demo-api", "geoqb", api)
	if *api.Spec.Replicas != 1 {
		t.Errorf("api replicas = %d, want 1 (sqlite single writer)", *api.Spec.Replicas)
	}
	if api.Spec.Strategy.Type != appsv1.RecreateDeploymentStrategyType {
		t.Errorf("sqlite api strategy = %s, want Recreate", api.Spec.Strategy.Type)
	}
	if !ownedByGeoQB(api.OwnerReferences) {
		t.Errorf("api deployment not owned by GeoQB (no GC)")
	}
	if len(api.Spec.Template.Spec.Volumes) != 1 {
		t.Errorf("sqlite api should mount the data volume")
	}

	mustGet(t, c, "demo-data", "geoqb", &corev1.PersistentVolumeClaim{})
	mustGet(t, c, "demo-secret-key", "geoqb", &corev1.Secret{})
	mustGet(t, c, "demo-config", "geoqb", &corev1.ConfigMap{})
	mustGet(t, c, "demo-api", "geoqb", &corev1.Service{})
	mustGet(t, c, "demo-web", "geoqb", &appsv1.Deployment{})
	mustGet(t, c, "demo-web", "geoqb", &corev1.Service{})
	// Ingress disabled by default.
	mustNotExist(t, c, "demo-ingress", "geoqb", &networkingv1.Ingress{})

	// Status was written.
	g := &geoqbv1alpha1.GeoQB{}
	mustGet(t, c, "demo", "geoqb", g)
	if g.Status.Phase == "" {
		t.Errorf("status phase not set")
	}
}

func TestReconcilePostgresNoPVCNoVolume(t *testing.T) {
	c := reconcile(t, postgresCR())

	mustNotExist(t, c, "prod-data", "geoqb", &corev1.PersistentVolumeClaim{})

	api := &appsv1.Deployment{}
	mustGet(t, c, "prod-api", "geoqb", api)
	if len(api.Spec.Template.Spec.Volumes) != 0 {
		t.Errorf("postgres api should not mount a data volume")
	}
	// DATABASE_URL comes from the user's secret.
	var dbEnv *corev1.EnvVar
	for i := range api.Spec.Template.Spec.Containers[0].Env {
		if api.Spec.Template.Spec.Containers[0].Env[i].Name == "DATABASE_URL" {
			dbEnv = &api.Spec.Template.Spec.Containers[0].Env[i]
		}
	}
	if dbEnv == nil || dbEnv.ValueFrom == nil || dbEnv.ValueFrom.SecretKeyRef == nil ||
		dbEnv.ValueFrom.SecretKeyRef.Name != "geoqb-db" {
		t.Errorf("postgres DATABASE_URL not wired from the provided secret: %+v", dbEnv)
	}
}

func TestReconcileUsesProvidedSecretKey(t *testing.T) {
	cr := postgresCR()
	cr.Spec.Config.SecretKeyRef = ptrSecretKeySelector("my-secret", "SECRET_KEY")
	c := reconcile(t, cr)
	// The operator must not create its own secret when the user supplied one.
	mustNotExist(t, c, "prod-secret-key", "geoqb", &corev1.Secret{})
}

func TestReconcileIngressToggle(t *testing.T) {
	cr := sqliteCR()
	cr.Spec.Ingress = geoqbv1alpha1.IngressSpec{Enabled: true, Host: "geoqb.example.com"}
	c := reconcile(t, cr)
	ing := &networkingv1.Ingress{}
	mustGet(t, c, "demo-ingress", "geoqb", ing)
	if !ownedByGeoQB(ing.OwnerReferences) {
		t.Errorf("ingress not owned by GeoQB")
	}
}

func ptrSecretKeySelector(name, key string) *corev1.SecretKeySelector {
	s := secretKeySelector(name, key)
	return &s
}

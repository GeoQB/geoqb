package controller

import (
	"context"
	"crypto/rand"
	"encoding/base64"
	"fmt"
	"strings"

	appsv1 "k8s.io/api/apps/v1"
	corev1 "k8s.io/api/core/v1"
	networkingv1 "k8s.io/api/networking/v1"
	apierrors "k8s.io/apimachinery/pkg/api/errors"
	"k8s.io/apimachinery/pkg/api/meta"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/runtime"
	"k8s.io/apimachinery/pkg/types"
	ctrl "sigs.k8s.io/controller-runtime"
	"sigs.k8s.io/controller-runtime/pkg/client"
	"sigs.k8s.io/controller-runtime/pkg/client/apiutil"
	"sigs.k8s.io/controller-runtime/pkg/controller/controllerutil"
	logf "sigs.k8s.io/controller-runtime/pkg/log"

	geoqbv1alpha1 "github.com/GeoQB/geoqb/operator/api/v1alpha1"
)

const fieldOwner = client.FieldOwner("geoqb-operator")

// GeoQBReconciler reconciles a GeoQB object into Deployments, Services, config
// and an optional Ingress.
type GeoQBReconciler struct {
	client.Client
	Scheme *runtime.Scheme
}

// +kubebuilder:rbac:groups=geoqb.io,resources=geoqbs,verbs=get;list;watch;create;update;patch;delete
// +kubebuilder:rbac:groups=geoqb.io,resources=geoqbs/status,verbs=get;update;patch
// +kubebuilder:rbac:groups=geoqb.io,resources=geoqbs/finalizers,verbs=update
// +kubebuilder:rbac:groups=apps,resources=deployments,verbs=get;list;watch;create;update;patch;delete
// +kubebuilder:rbac:groups="",resources=services;configmaps;secrets;persistentvolumeclaims,verbs=get;list;watch;create;update;patch;delete
// +kubebuilder:rbac:groups=networking.k8s.io,resources=ingresses,verbs=get;list;watch;create;update;patch;delete
// +kubebuilder:rbac:groups="",resources=events,verbs=create;patch

// Reconcile drives the actual cluster state toward the GeoQB spec.
func (r *GeoQBReconciler) Reconcile(ctx context.Context, req ctrl.Request) (ctrl.Result, error) {
	log := logf.FromContext(ctx)

	g := &geoqbv1alpha1.GeoQB{}
	if err := r.Get(ctx, req.NamespacedName, g); err != nil {
		// Not found: owner references garbage-collect the children.
		return ctrl.Result{}, client.IgnoreNotFound(err)
	}

	if err := r.reconcileResources(ctx, g); err != nil {
		log.Error(err, "reconcile failed")
		r.setReady(g, metav1.ConditionFalse, "ReconcileError", err.Error())
		g.Status.Phase = "Error"
		_ = r.updateStatus(ctx, g)
		return ctrl.Result{}, err
	}

	if err := r.refreshStatus(ctx, g); err != nil {
		return ctrl.Result{}, err
	}
	return ctrl.Result{}, nil
}

// validateSpec rejects configurations that would otherwise produce an invalid or
// confusing Kubernetes object, with a clear message in the Ready condition.
func validateSpec(g *geoqbv1alpha1.GeoQB) error {
	switch g.Spec.Database.Type {
	case geoqbv1alpha1.DatabasePostgres:
		pg := g.Spec.Database.Postgres
		if pg == nil || pg.URLSecretRef.Name == "" || pg.URLSecretRef.Key == "" {
			return fmt.Errorf(
				"spec.database.postgres.urlSecretRef (name and key) is required when database.type is Postgres")
		}
	case geoqbv1alpha1.DatabaseSQLite:
		if p := sqlitePath(g); !strings.HasPrefix(p, "/") {
			return fmt.Errorf("spec.database.sqlite.path must be absolute (start with '/'), got %q", p)
		}
	}
	return nil
}

func (r *GeoQBReconciler) reconcileResources(ctx context.Context, g *geoqbv1alpha1.GeoQB) error {
	if err := validateSpec(g); err != nil {
		return err
	}

	// SECRET_KEY: generate and own one only when the user did not supply a Secret.
	if g.Spec.Config.SecretKeyRef == nil {
		if err := r.ensureSecretKey(ctx, g); err != nil {
			return fmt.Errorf("secret key: %w", err)
		}
	}

	if err := r.apply(ctx, g, buildConfigMap(g)); err != nil {
		return fmt.Errorf("configmap: %w", err)
	}

	if g.Spec.Database.Type == geoqbv1alpha1.DatabaseSQLite {
		if err := r.ensurePVC(ctx, g); err != nil {
			return fmt.Errorf("pvc: %w", err)
		}
	}

	if err := r.apply(ctx, g, buildAPIDeployment(g)); err != nil {
		return fmt.Errorf("api deployment: %w", err)
	}
	if err := r.apply(ctx, g, buildAPIService(g)); err != nil {
		return fmt.Errorf("api service: %w", err)
	}
	if err := r.apply(ctx, g, buildWebDeployment(g)); err != nil {
		return fmt.Errorf("web deployment: %w", err)
	}
	if err := r.apply(ctx, g, buildWebService(g)); err != nil {
		return fmt.Errorf("web service: %w", err)
	}

	if g.Spec.Ingress.Enabled {
		if err := r.apply(ctx, g, buildIngress(g)); err != nil {
			return fmt.Errorf("ingress: %w", err)
		}
	} else {
		if err := r.deleteIfExists(ctx, &networkingv1.Ingress{
			ObjectMeta: metav1.ObjectMeta{Name: ingressName(g), Namespace: g.Namespace},
		}); err != nil {
			return fmt.Errorf("remove ingress: %w", err)
		}
	}
	return nil
}

// apply reconciles an owned object with server-side apply: the operator owns only
// the fields it sets, so server-defaulted fields (Service ClusterIP, Deployment
// rollout defaults, the deployment.kubernetes.io/revision annotation) are left
// untouched and reconcile converges to a no-op once the desired state is met.
func (r *GeoQBReconciler) apply(ctx context.Context, g *geoqbv1alpha1.GeoQB, desired client.Object) error {
	if err := controllerutil.SetControllerReference(g, desired, r.Scheme); err != nil {
		return err
	}
	gvk, err := apiutil.GVKForObject(desired, r.Scheme)
	if err != nil {
		return err
	}
	desired.GetObjectKind().SetGroupVersionKind(gvk)
	return r.Patch(ctx, desired, client.Apply, fieldOwner, client.ForceOwnership)
}

// ensureSecretKey creates an owned Secret holding a random SECRET_KEY, once. It
// is never rotated automatically: rotating it would invalidate every session.
func (r *GeoQBReconciler) ensureSecretKey(ctx context.Context, g *geoqbv1alpha1.GeoQB) error {
	sec := &corev1.Secret{}
	err := r.Get(ctx, types.NamespacedName{Name: secretName(g), Namespace: g.Namespace}, sec)
	if err == nil {
		return nil
	}
	if !apierrors.IsNotFound(err) {
		return err
	}
	key, err := randomKey()
	if err != nil {
		return err
	}
	sec = &corev1.Secret{
		ObjectMeta: metav1.ObjectMeta{Name: secretName(g), Namespace: g.Namespace, Labels: componentLabels(g, "api")},
		Type:       corev1.SecretTypeOpaque,
		StringData: map[string]string{secretKeyField: key},
	}
	if err := controllerutil.SetControllerReference(g, sec, r.Scheme); err != nil {
		return err
	}
	return r.Create(ctx, sec)
}

// ensurePVC creates the SQLite data volume once; its spec is largely immutable.
func (r *GeoQBReconciler) ensurePVC(ctx context.Context, g *geoqbv1alpha1.GeoQB) error {
	pvc := &corev1.PersistentVolumeClaim{}
	err := r.Get(ctx, types.NamespacedName{Name: pvcName(g), Namespace: g.Namespace}, pvc)
	if err == nil {
		return nil
	}
	if !apierrors.IsNotFound(err) {
		return err
	}
	pvc = buildPVC(g)
	if err := controllerutil.SetControllerReference(g, pvc, r.Scheme); err != nil {
		return err
	}
	return r.Create(ctx, pvc)
}

func (r *GeoQBReconciler) deleteIfExists(ctx context.Context, obj client.Object) error {
	err := r.Delete(ctx, obj)
	if apierrors.IsNotFound(err) {
		return nil
	}
	return err
}

// --- status --------------------------------------------------------------

func componentStatus(dep *appsv1.Deployment) geoqbv1alpha1.ComponentStatus {
	return geoqbv1alpha1.ComponentStatus{
		Ready:   dep.Status.AvailableReplicas,
		Desired: ptrVal(dep.Spec.Replicas),
	}
}

// deploymentReady is true only once the Deployment has observed its latest spec
// and that spec is fully rolled out (so a mid-rollout or failing update is not
// reported Ready). A desired count of 0 is a satisfied steady state.
func deploymentReady(dep *appsv1.Deployment) bool {
	desired := ptrVal(dep.Spec.Replicas)
	return dep.Status.ObservedGeneration >= dep.Generation &&
		dep.Status.UpdatedReplicas == desired &&
		dep.Status.AvailableReplicas >= desired
}

func (r *GeoQBReconciler) refreshStatus(ctx context.Context, g *geoqbv1alpha1.GeoQB) error {
	api := &appsv1.Deployment{}
	if err := r.Get(ctx, types.NamespacedName{Name: apiName(g), Namespace: g.Namespace}, api); err != nil {
		return client.IgnoreNotFound(err)
	}
	web := &appsv1.Deployment{}
	if err := r.Get(ctx, types.NamespacedName{Name: webName(g), Namespace: g.Namespace}, web); err != nil {
		return client.IgnoreNotFound(err)
	}

	g.Status.API = componentStatus(api)
	g.Status.Web = componentStatus(web)
	g.Status.ObservedGeneration = g.Generation

	if deploymentReady(api) && deploymentReady(web) {
		g.Status.Phase = "Ready"
		r.setReady(g, metav1.ConditionTrue, "AllReplicasReady", "API and dashboard are rolled out and available")
	} else {
		g.Status.Phase = "Reconciling"
		r.setReady(g, metav1.ConditionFalse, "RolloutInProgress",
			fmt.Sprintf("api %d/%d, web %d/%d available",
				g.Status.API.Ready, g.Status.API.Desired, g.Status.Web.Ready, g.Status.Web.Desired))
	}
	return r.updateStatus(ctx, g)
}

func (r *GeoQBReconciler) setReady(g *geoqbv1alpha1.GeoQB, status metav1.ConditionStatus, reason, msg string) {
	meta.SetStatusCondition(&g.Status.Conditions, metav1.Condition{
		Type:               "Ready",
		Status:             status,
		Reason:             reason,
		Message:            msg,
		ObservedGeneration: g.Generation,
	})
}

func (r *GeoQBReconciler) updateStatus(ctx context.Context, g *geoqbv1alpha1.GeoQB) error {
	return r.Status().Update(ctx, g)
}

// --- setup ---------------------------------------------------------------

// SetupWithManager wires the controller to watch GeoQB and the resources it owns.
func (r *GeoQBReconciler) SetupWithManager(mgr ctrl.Manager) error {
	return ctrl.NewControllerManagedBy(mgr).
		For(&geoqbv1alpha1.GeoQB{}).
		Owns(&appsv1.Deployment{}).
		Owns(&corev1.Service{}).
		Owns(&corev1.ConfigMap{}).
		Owns(&corev1.Secret{}).
		Owns(&corev1.PersistentVolumeClaim{}).
		Owns(&networkingv1.Ingress{}).
		Complete(r)
}

func randomKey() (string, error) {
	buf := make([]byte, 48)
	if _, err := rand.Read(buf); err != nil {
		return "", err
	}
	return base64.RawURLEncoding.EncodeToString(buf), nil
}

func ptrVal(p *int32) int32 {
	if p == nil {
		return 0
	}
	return *p
}

package controller

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"path"
	"sort"
	"strconv"

	appsv1 "k8s.io/api/apps/v1"
	corev1 "k8s.io/api/core/v1"
	networkingv1 "k8s.io/api/networking/v1"
	"k8s.io/apimachinery/pkg/api/resource"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/util/intstr"

	geoqbv1alpha1 "github.com/GeoQB/geoqb/operator/api/v1alpha1"
)

const (
	defaultAPIImage    = "geoqb-api:latest"
	defaultWebImage    = "geoqb-web:latest"
	apiPort            = 8000
	webPort            = 3000
	servicePort        = 80
	defaultSQLitePath  = "/data/geoqb.db"
	secretKeyField     = "SECRET_KEY"
	databaseURLField   = "DATABASE_URL"
	checksumAnnotation = "geoqb.io/config-checksum"
	// The application images run as these non-root users (geoqb-api/Dockerfile,
	// geoqb-web/Dockerfile). RunAsNonRoot needs a numeric uid or the kubelet
	// refuses to start a container whose image USER is a name.
	apiUID int64 = 1000
	webUID int64 = 1001
)

// --- names ---------------------------------------------------------------

func name(g *geoqbv1alpha1.GeoQB, suffix string) string {
	return fmt.Sprintf("%s-%s", g.Name, suffix)
}

func apiName(g *geoqbv1alpha1.GeoQB) string     { return name(g, "api") }
func webName(g *geoqbv1alpha1.GeoQB) string     { return name(g, "web") }
func configName(g *geoqbv1alpha1.GeoQB) string  { return name(g, "config") }
func secretName(g *geoqbv1alpha1.GeoQB) string  { return name(g, "secret-key") }
func pvcName(g *geoqbv1alpha1.GeoQB) string     { return name(g, "data") }
func ingressName(g *geoqbv1alpha1.GeoQB) string { return name(g, "ingress") }

// --- labels --------------------------------------------------------------

func baseLabels(g *geoqbv1alpha1.GeoQB) map[string]string {
	return map[string]string{
		"app.kubernetes.io/name":       "geoqb",
		"app.kubernetes.io/instance":   g.Name,
		"app.kubernetes.io/managed-by": "geoqb-operator",
	}
}

func componentLabels(g *geoqbv1alpha1.GeoQB, component string) map[string]string {
	l := baseLabels(g)
	l["app.kubernetes.io/component"] = component
	return l
}

// --- defaults ------------------------------------------------------------

func apiImage(g *geoqbv1alpha1.GeoQB) string {
	if g.Spec.API.Image != "" {
		return g.Spec.API.Image
	}
	return defaultAPIImage
}

func webImage(g *geoqbv1alpha1.GeoQB) string {
	if g.Spec.Web.Image != "" {
		return g.Spec.Web.Image
	}
	return defaultWebImage
}

func replicas(spec *int32) int32 {
	if spec != nil {
		return *spec
	}
	return 1
}

// apiReplicas pins the API to a single replica on SQLite: the file lives on one
// ReadWriteOnce volume that only one pod can mount at a time.
func apiReplicas(g *geoqbv1alpha1.GeoQB) int32 {
	if g.Spec.Database.Type == geoqbv1alpha1.DatabaseSQLite {
		return 1
	}
	return replicas(g.Spec.API.Replicas)
}

func sqlitePath(g *geoqbv1alpha1.GeoQB) string {
	if g.Spec.Database.SQLite != nil && g.Spec.Database.SQLite.Path != "" {
		return g.Spec.Database.SQLite.Path
	}
	return defaultSQLitePath
}

func sqliteSize(g *geoqbv1alpha1.GeoQB) resource.Quantity {
	if g.Spec.Database.SQLite != nil && !g.Spec.Database.SQLite.Size.IsZero() {
		return g.Spec.Database.SQLite.Size
	}
	return resource.MustParse("1Gi")
}

// webAPIURL is the bare API origin the dashboard calls. The dashboard appends
// "/api/v1" itself (geoqb-web/src/lib/api.ts), so this must NOT include a path.
func webAPIURL(g *geoqbv1alpha1.GeoQB) string {
	if g.Spec.Config.APIBaseURL != "" {
		return g.Spec.Config.APIBaseURL
	}
	if g.Spec.Ingress.Enabled {
		if g.Spec.Ingress.APIHost != "" {
			return "https://" + g.Spec.Ingress.APIHost
		}
		if g.Spec.Ingress.Host != "" {
			// Single host: the API is served under /api, so the dashboard's own
			// "/api/v1" suffix lands on https://host/api/v1 — the bare host here.
			return "https://" + g.Spec.Ingress.Host
		}
	}
	// In-cluster default: the API Service.
	return fmt.Sprintf("http://%s:%d", apiName(g), servicePort)
}

func corsOrigins(g *geoqbv1alpha1.GeoQB) []string {
	if len(g.Spec.Config.CORSOrigins) > 0 {
		return g.Spec.Config.CORSOrigins
	}
	if g.Spec.Ingress.Enabled && g.Spec.Ingress.Host != "" {
		return []string{"https://" + g.Spec.Ingress.Host}
	}
	return nil
}

// --- security ------------------------------------------------------------

func podSecurityContext(uid int64) *corev1.PodSecurityContext {
	return &corev1.PodSecurityContext{
		RunAsNonRoot:   boolPtr(true),
		RunAsUser:      int64Ptr(uid),
		RunAsGroup:     int64Ptr(uid),
		FSGroup:        int64Ptr(uid), // make a mounted RWO volume writable by the user
		SeccompProfile: &corev1.SeccompProfile{Type: corev1.SeccompProfileTypeRuntimeDefault},
	}
}

func containerSecurityContext() *corev1.SecurityContext {
	return &corev1.SecurityContext{
		RunAsNonRoot:             boolPtr(true),
		AllowPrivilegeEscalation: boolPtr(false),
		Capabilities:             &corev1.Capabilities{Drop: []corev1.Capability{"ALL"}},
	}
}

// --- config map (non-secret env) -----------------------------------------

func jsonList(values []string) string {
	b, _ := json.Marshal(values)
	return string(b)
}

func configData(g *geoqbv1alpha1.GeoQB) map[string]string {
	data := map[string]string{
		"ENVIRONMENT": "production",
		// Required by the API's settings but unused by it (mirrors the demo).
		"REDIS_URL":           "redis://localhost:6379/0",
		"TIGERGRAPH_HOST":     "localhost",
		"TIGERGRAPH_USERNAME": "unused",
		"TIGERGRAPH_PASSWORD": "unused",
	}
	if len(g.Spec.Config.OverpassURLs) > 0 {
		data["OVERPASS_URLS"] = jsonList(g.Spec.Config.OverpassURLs)
	}
	if origins := corsOrigins(g); len(origins) > 0 {
		data["CORS_ORIGINS"] = jsonList(origins)
	}
	if g.Spec.Config.FreePlanLayerLimit != nil {
		data["FREE_PLAN_LAYER_LIMIT"] = strconv.Itoa(int(*g.Spec.Config.FreePlanLayerLimit))
	}
	if g.Spec.Config.FreePlanQueryLimit != nil {
		data["FREE_PLAN_QUERY_LIMIT"] = strconv.Itoa(int(*g.Spec.Config.FreePlanQueryLimit))
	}
	return data
}

func buildConfigMap(g *geoqbv1alpha1.GeoQB) *corev1.ConfigMap {
	return &corev1.ConfigMap{
		ObjectMeta: metav1.ObjectMeta{
			Name:      configName(g),
			Namespace: g.Namespace,
			Labels:    componentLabels(g, "api"),
		},
		Data: configData(g),
	}
}

// configChecksum is a stable hash of the rendered config, stamped on the API pod
// template so a config change rolls the API pods (EnvFrom is read only at start).
func configChecksum(g *geoqbv1alpha1.GeoQB) string {
	data := configData(g)
	keys := make([]string, 0, len(data))
	for k := range data {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	h := sha256.New()
	for _, k := range keys {
		h.Write([]byte(k))
		h.Write([]byte{0})
		h.Write([]byte(data[k]))
		h.Write([]byte{0})
	}
	return hex.EncodeToString(h.Sum(nil))
}

// --- api deployment ------------------------------------------------------

func secretKeyEnvSource(g *geoqbv1alpha1.GeoQB) *corev1.EnvVarSource {
	if ref := g.Spec.Config.SecretKeyRef; ref != nil {
		return &corev1.EnvVarSource{SecretKeyRef: ref.DeepCopy()}
	}
	return &corev1.EnvVarSource{SecretKeyRef: &corev1.SecretKeySelector{
		LocalObjectReference: corev1.LocalObjectReference{Name: secretName(g)},
		Key:                  secretKeyField,
	}}
}

func databaseURLEnv(g *geoqbv1alpha1.GeoQB) corev1.EnvVar {
	if g.Spec.Database.Type == geoqbv1alpha1.DatabaseSQLite {
		// SQLAlchemy absolute SQLite URL: four slashes before the absolute path.
		return corev1.EnvVar{Name: databaseURLField, Value: "sqlite:///" + sqlitePath(g)}
	}
	// Postgres: the reconciler validates the block is present before building this.
	sel := g.Spec.Database.Postgres.URLSecretRef.DeepCopy()
	return corev1.EnvVar{Name: databaseURLField, ValueFrom: &corev1.EnvVarSource{SecretKeyRef: sel}}
}

func apiEnv(g *geoqbv1alpha1.GeoQB) []corev1.EnvVar {
	env := []corev1.EnvVar{
		{Name: secretKeyField, ValueFrom: secretKeyEnvSource(g)},
		databaseURLEnv(g),
	}
	env = append(env, g.Spec.Config.ExtraEnv...)
	env = append(env, g.Spec.API.Env...)
	return env
}

func probe(path string, port int32, initial int32) *corev1.Probe {
	return &corev1.Probe{
		ProbeHandler: corev1.ProbeHandler{HTTPGet: &corev1.HTTPGetAction{
			Path: path, Port: intstr.FromInt32(port),
		}},
		InitialDelaySeconds: initial, PeriodSeconds: 10, TimeoutSeconds: 5, FailureThreshold: 6,
	}
}

func buildAPIDeployment(g *geoqbv1alpha1.GeoQB) *appsv1.Deployment {
	labels := componentLabels(g, "api")
	reps := apiReplicas(g)

	container := corev1.Container{
		Name:            "api",
		Image:           apiImage(g),
		ImagePullPolicy: corev1.PullIfNotPresent,
		Ports:           []corev1.ContainerPort{{Name: "http", ContainerPort: apiPort}},
		EnvFrom: []corev1.EnvFromSource{{
			ConfigMapRef: &corev1.ConfigMapEnvSource{
				LocalObjectReference: corev1.LocalObjectReference{Name: configName(g)},
			},
		}},
		Env:             apiEnv(g),
		Resources:       g.Spec.API.Resources,
		LivenessProbe:   probe("/health", apiPort, 10),
		ReadinessProbe:  probe("/health", apiPort, 5),
		SecurityContext: containerSecurityContext(),
	}

	podSpec := corev1.PodSpec{
		Containers:      []corev1.Container{container},
		SecurityContext: podSecurityContext(apiUID),
	}
	strategy := appsv1.DeploymentStrategy{Type: appsv1.RollingUpdateDeploymentStrategyType}

	if g.Spec.Database.Type == geoqbv1alpha1.DatabaseSQLite {
		// One writer: mount the data volume and recreate (never two pods at once).
		mountDir := path.Dir(sqlitePath(g))
		podSpec.Containers[0].VolumeMounts = []corev1.VolumeMount{{Name: "data", MountPath: mountDir}}
		podSpec.Volumes = []corev1.Volume{{
			Name: "data",
			VolumeSource: corev1.VolumeSource{PersistentVolumeClaim: &corev1.PersistentVolumeClaimVolumeSource{
				ClaimName: pvcName(g),
			}},
		}}
		strategy = appsv1.DeploymentStrategy{Type: appsv1.RecreateDeploymentStrategyType}
	}

	return &appsv1.Deployment{
		ObjectMeta: metav1.ObjectMeta{Name: apiName(g), Namespace: g.Namespace, Labels: labels},
		Spec: appsv1.DeploymentSpec{
			Replicas: int32Ptr(reps),
			Strategy: strategy,
			Selector: &metav1.LabelSelector{MatchLabels: labels},
			Template: corev1.PodTemplateSpec{
				ObjectMeta: metav1.ObjectMeta{
					Labels:      labels,
					Annotations: map[string]string{checksumAnnotation: configChecksum(g)},
				},
				Spec: podSpec,
			},
		},
	}
}

// --- web deployment ------------------------------------------------------

func buildWebDeployment(g *geoqbv1alpha1.GeoQB) *appsv1.Deployment {
	labels := componentLabels(g, "web")
	env := []corev1.EnvVar{
		{Name: "NODE_ENV", Value: "production"},
		{Name: "PORT", Value: strconv.Itoa(webPort)},
		{Name: "NEXT_PUBLIC_API_URL", Value: webAPIURL(g)},
	}
	env = append(env, g.Spec.Web.Env...)

	container := corev1.Container{
		Name:            "web",
		Image:           webImage(g),
		ImagePullPolicy: corev1.PullIfNotPresent,
		Ports:           []corev1.ContainerPort{{Name: "http", ContainerPort: webPort}},
		Env:             env,
		Resources:       g.Spec.Web.Resources,
		LivenessProbe:   probe("/", webPort, 10),
		ReadinessProbe:  probe("/", webPort, 5),
		SecurityContext: containerSecurityContext(),
	}

	return &appsv1.Deployment{
		ObjectMeta: metav1.ObjectMeta{Name: webName(g), Namespace: g.Namespace, Labels: labels},
		Spec: appsv1.DeploymentSpec{
			Replicas: int32Ptr(replicas(g.Spec.Web.Replicas)),
			Selector: &metav1.LabelSelector{MatchLabels: labels},
			Template: corev1.PodTemplateSpec{
				ObjectMeta: metav1.ObjectMeta{Labels: labels},
				Spec: corev1.PodSpec{
					Containers:      []corev1.Container{container},
					SecurityContext: podSecurityContext(webUID),
				},
			},
		},
	}
}

// --- services ------------------------------------------------------------

func buildService(g *geoqbv1alpha1.GeoQB, svcName, component string, svcType corev1.ServiceType) *corev1.Service {
	if svcType == "" {
		svcType = corev1.ServiceTypeClusterIP
	}
	return &corev1.Service{
		ObjectMeta: metav1.ObjectMeta{Name: svcName, Namespace: g.Namespace, Labels: componentLabels(g, component)},
		Spec: corev1.ServiceSpec{
			Type:     svcType,
			Selector: componentLabels(g, component),
			Ports: []corev1.ServicePort{{
				Name:       "http",
				Port:       servicePort,
				TargetPort: intstr.FromString("http"),
				Protocol:   corev1.ProtocolTCP,
			}},
		},
	}
}

func buildAPIService(g *geoqbv1alpha1.GeoQB) *corev1.Service {
	return buildService(g, apiName(g), "api", g.Spec.API.ServiceType)
}

func buildWebService(g *geoqbv1alpha1.GeoQB) *corev1.Service {
	return buildService(g, webName(g), "web", g.Spec.Web.ServiceType)
}

// --- pvc -----------------------------------------------------------------

func buildPVC(g *geoqbv1alpha1.GeoQB) *corev1.PersistentVolumeClaim {
	pvc := &corev1.PersistentVolumeClaim{
		ObjectMeta: metav1.ObjectMeta{Name: pvcName(g), Namespace: g.Namespace, Labels: componentLabels(g, "api")},
		Spec: corev1.PersistentVolumeClaimSpec{
			AccessModes: []corev1.PersistentVolumeAccessMode{corev1.ReadWriteOnce},
			Resources: corev1.VolumeResourceRequirements{
				Requests: corev1.ResourceList{corev1.ResourceStorage: sqliteSize(g)},
			},
		},
	}
	if g.Spec.Database.SQLite != nil {
		pvc.Spec.StorageClassName = g.Spec.Database.SQLite.StorageClassName
	}
	return pvc
}

// --- ingress -------------------------------------------------------------

func buildIngress(g *geoqbv1alpha1.GeoQB) *networkingv1.Ingress {
	pathType := networkingv1.PathTypePrefix
	webBackend := networkingv1.IngressBackend{Service: &networkingv1.IngressServiceBackend{
		Name: webName(g), Port: networkingv1.ServiceBackendPort{Number: servicePort},
	}}
	apiBackend := networkingv1.IngressBackend{Service: &networkingv1.IngressServiceBackend{
		Name: apiName(g), Port: networkingv1.ServiceBackendPort{Number: servicePort},
	}}

	var rules []networkingv1.IngressRule
	if g.Spec.Ingress.APIHost != "" {
		// Dashboard on Host, API on its own APIHost.
		rules = append(rules,
			httpRule(g.Spec.Ingress.Host, []networkingv1.HTTPIngressPath{
				{Path: "/", PathType: &pathType, Backend: webBackend},
			}),
			httpRule(g.Spec.Ingress.APIHost, []networkingv1.HTTPIngressPath{
				{Path: "/", PathType: &pathType, Backend: apiBackend},
			}),
		)
	} else {
		// Single host: /api -> API, everything else -> dashboard.
		rules = append(rules, httpRule(g.Spec.Ingress.Host, []networkingv1.HTTPIngressPath{
			{Path: "/api", PathType: &pathType, Backend: apiBackend},
			{Path: "/", PathType: &pathType, Backend: webBackend},
		}))
	}

	ing := &networkingv1.Ingress{
		ObjectMeta: metav1.ObjectMeta{
			Name:        ingressName(g),
			Namespace:   g.Namespace,
			Labels:      baseLabels(g),
			Annotations: g.Spec.Ingress.Annotations,
		},
		Spec: networkingv1.IngressSpec{
			IngressClassName: g.Spec.Ingress.ClassName,
			Rules:            rules,
		},
	}
	if g.Spec.Ingress.TLSSecretName != "" {
		hosts := []string{g.Spec.Ingress.Host}
		if g.Spec.Ingress.APIHost != "" {
			hosts = append(hosts, g.Spec.Ingress.APIHost)
		}
		ing.Spec.TLS = []networkingv1.IngressTLS{{Hosts: hosts, SecretName: g.Spec.Ingress.TLSSecretName}}
	}
	return ing
}

func httpRule(host string, paths []networkingv1.HTTPIngressPath) networkingv1.IngressRule {
	return networkingv1.IngressRule{
		Host: host,
		IngressRuleValue: networkingv1.IngressRuleValue{
			HTTP: &networkingv1.HTTPIngressRuleValue{Paths: paths},
		},
	}
}

// --- small helpers -------------------------------------------------------

func boolPtr(b bool) *bool    { return &b }
func int32Ptr(i int32) *int32 { return &i }
func int64Ptr(i int64) *int64 { return &i }

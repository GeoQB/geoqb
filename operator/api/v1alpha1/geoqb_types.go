package v1alpha1

import (
	corev1 "k8s.io/api/core/v1"
	"k8s.io/apimachinery/pkg/api/resource"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
)

// DatabaseType selects how the API's database is provided.
type DatabaseType string

const (
	// DatabasePostgres wires DATABASE_URL from a Secret the user provides.
	DatabasePostgres DatabaseType = "Postgres"
	// DatabaseSQLite stores the database on a PersistentVolume (single replica).
	DatabaseSQLite DatabaseType = "SQLite"
)

// ComponentSpec is the shared shape for the API and Web deployments.
type ComponentSpec struct {
	// Image is the container image to run. Defaults to geoqb-api:latest /
	// geoqb-web:latest; set it to your registry path for a real cluster.
	// +optional
	Image string `json:"image,omitempty"`
	// Replicas is the desired number of pods. Ignored for the API when the
	// database is SQLite, which is pinned to a single replica. Defaults to 1.
	// +optional
	// +kubebuilder:validation:Minimum=0
	Replicas *int32 `json:"replicas,omitempty"`
	// Resources are the container resource requests and limits.
	// +optional
	Resources corev1.ResourceRequirements `json:"resources,omitempty"`
	// Env is extra environment for the container, appended last so it can
	// override the operator's defaults.
	// +optional
	Env []corev1.EnvVar `json:"env,omitempty"`
	// ServiceType is the Service type for this component (default ClusterIP).
	// +optional
	ServiceType corev1.ServiceType `json:"serviceType,omitempty"`
}

// PostgresSpec points at a Secret key holding the full SQLAlchemy database URL.
type PostgresSpec struct {
	// URLSecretRef references a Secret key whose value is the full DATABASE_URL,
	// e.g. postgresql+psycopg://user:pass@host:5432/geoqb.
	URLSecretRef corev1.SecretKeySelector `json:"urlSecretRef"`
}

// SQLiteSpec configures the PersistentVolume that backs a SQLite database.
type SQLiteSpec struct {
	// StorageClassName is the PVC storage class; empty uses the cluster default.
	// +optional
	StorageClassName *string `json:"storageClassName,omitempty"`
	// Size is the PVC size. Defaults to 1Gi.
	// +optional
	Size resource.Quantity `json:"size,omitempty"`
	// Path is the database file path on the mounted volume. Defaults to
	// /data/geoqb.db.
	// +optional
	Path string `json:"path,omitempty"`
}

// DatabaseSpec selects and configures the database.
type DatabaseSpec struct {
	// Type is Postgres or SQLite.
	// +kubebuilder:validation:Enum=Postgres;SQLite
	Type DatabaseType `json:"type"`
	// Postgres configures an external PostgreSQL database.
	// +optional
	Postgres *PostgresSpec `json:"postgres,omitempty"`
	// SQLite configures a PersistentVolume-backed SQLite database.
	// +optional
	SQLite *SQLiteSpec `json:"sqlite,omitempty"`
}

// IngressSpec configures the optional Ingress in front of the Web (and API).
type IngressSpec struct {
	// Enabled creates an Ingress when true.
	// +optional
	Enabled bool `json:"enabled,omitempty"`
	// ClassName is the IngressClass name.
	// +optional
	ClassName *string `json:"className,omitempty"`
	// Host serves the dashboard. When APIHost is empty the API is served under
	// /api on this same host.
	// +optional
	Host string `json:"host,omitempty"`
	// APIHost, when set, serves the API on its own host instead of /api.
	// +optional
	APIHost string `json:"apiHost,omitempty"`
	// Annotations are added to the Ingress (e.g. cert-manager, nginx rewrites).
	// +optional
	Annotations map[string]string `json:"annotations,omitempty"`
	// TLSSecretName, when set, terminates TLS for the host(s) with this Secret.
	// +optional
	TLSSecretName string `json:"tlsSecretName,omitempty"`
}

// ConfigSpec holds non-image application settings.
type ConfigSpec struct {
	// SecretKeyRef references a Secret key holding the API SECRET_KEY used to
	// sign logins. When unset the operator generates one and stores it in a
	// Secret it owns, created once and never rotated automatically.
	// +optional
	SecretKeyRef *corev1.SecretKeySelector `json:"secretKeyRef,omitempty"`
	// OverpassURLs overrides the public Overpass endpoints the API tries.
	// +optional
	OverpassURLs []string `json:"overpassUrls,omitempty"`
	// CORSOrigins is the list of browser origins the API accepts. Defaults to
	// the Ingress host (https) when one is set.
	// +optional
	CORSOrigins []string `json:"corsOrigins,omitempty"`
	// FreePlanLayerLimit overrides the API's free-plan layer quota.
	// +optional
	FreePlanLayerLimit *int32 `json:"freePlanLayerLimit,omitempty"`
	// FreePlanQueryLimit overrides the API's free-plan query quota.
	// +optional
	FreePlanQueryLimit *int32 `json:"freePlanQueryLimit,omitempty"`
	// APIBaseURL is the public URL the dashboard calls (NEXT_PUBLIC_API_URL).
	// Note the Web image bakes this at build time; this sets the runtime value
	// and is authoritative only when the image was built to read it at runtime.
	// +optional
	APIBaseURL string `json:"apiBaseUrl,omitempty"`
	// ExtraEnv is extra environment applied to the API container.
	// +optional
	ExtraEnv []corev1.EnvVar `json:"extraEnv,omitempty"`
}

// GeoQBSpec is the desired state of a GeoQB stack.
type GeoQBSpec struct {
	// API configures the FastAPI backend (geoqb-api).
	// +optional
	API ComponentSpec `json:"api,omitempty"`
	// Web configures the Next.js dashboard (geoqb-web).
	// +optional
	Web ComponentSpec `json:"web,omitempty"`
	// Database selects and configures the database.
	Database DatabaseSpec `json:"database"`
	// Ingress optionally exposes the stack outside the cluster.
	// +optional
	Ingress IngressSpec `json:"ingress,omitempty"`
	// Config holds non-image application settings.
	// +optional
	Config ConfigSpec `json:"config,omitempty"`
}

// ComponentStatus reports a deployment's pod readiness.
type ComponentStatus struct {
	// +optional
	Ready int32 `json:"ready"`
	// +optional
	Desired int32 `json:"desired"`
}

// GeoQBStatus is the observed state of a GeoQB stack.
type GeoQBStatus struct {
	// Phase is a coarse summary: Pending, Reconciling, Ready or Error.
	// +optional
	Phase string `json:"phase,omitempty"`
	// ObservedGeneration is the .metadata.generation last reconciled.
	// +optional
	ObservedGeneration int64 `json:"observedGeneration,omitempty"`
	// Conditions holds the detailed state, keyed by type (e.g. Ready).
	// +optional
	// +listType=map
	// +listMapKey=type
	Conditions []metav1.Condition `json:"conditions,omitempty"`
	// API reports the backend's pod readiness.
	// +optional
	API ComponentStatus `json:"api,omitempty"`
	// Web reports the dashboard's pod readiness.
	// +optional
	Web ComponentStatus `json:"web,omitempty"`
}

// +kubebuilder:object:root=true
// +kubebuilder:subresource:status
// +kubebuilder:resource:shortName=gq
// +kubebuilder:printcolumn:name="Phase",type=string,JSONPath=`.status.phase`
// +kubebuilder:printcolumn:name="DB",type=string,JSONPath=`.spec.database.type`
// +kubebuilder:printcolumn:name="API",type=string,JSONPath=`.status.api.ready`
// +kubebuilder:printcolumn:name="Web",type=string,JSONPath=`.status.web.ready`
// +kubebuilder:printcolumn:name="Age",type=date,JSONPath=`.metadata.creationTimestamp`

// GeoQB runs and manages a GeoQB stack (API + dashboard) on Kubernetes.
type GeoQB struct {
	metav1.TypeMeta   `json:",inline"`
	metav1.ObjectMeta `json:"metadata,omitempty"`

	Spec   GeoQBSpec   `json:"spec,omitempty"`
	Status GeoQBStatus `json:"status,omitempty"`
}

// +kubebuilder:object:root=true

// GeoQBList contains a list of GeoQB.
type GeoQBList struct {
	metav1.TypeMeta `json:",inline"`
	metav1.ListMeta `json:"metadata,omitempty"`
	Items           []GeoQB `json:"items"`
}

func init() {
	SchemeBuilder.Register(&GeoQB{}, &GeoQBList{})
}

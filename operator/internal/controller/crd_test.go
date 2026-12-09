package controller

import (
	"os"
	"testing"

	apiextensions "k8s.io/apiextensions-apiserver/pkg/apis/apiextensions"
	apiextensionsv1 "k8s.io/apiextensions-apiserver/pkg/apis/apiextensions/v1"
	structuralschema "k8s.io/apiextensions-apiserver/pkg/apiserver/schema"
	"k8s.io/apimachinery/pkg/util/validation/field"
	"sigs.k8s.io/yaml"
)

// TestCRDIsStructural parses the hand-maintained CRD and builds the structural
// schema the API server builds, so a malformed schema fails here instead of on
// `kubectl apply`.
func TestCRDIsStructural(t *testing.T) {
	raw, err := os.ReadFile("../../config/crd/bases/geoqb.io_geoqbs.yaml")
	if err != nil {
		t.Fatalf("read CRD: %v", err)
	}
	crd := &apiextensionsv1.CustomResourceDefinition{}
	if err := yaml.Unmarshal(raw, crd); err != nil {
		t.Fatalf("unmarshal CRD: %v", err)
	}
	if crd.Spec.Group != "geoqb.io" || crd.Spec.Names.Kind != "GeoQB" {
		t.Fatalf("unexpected group/kind: %s/%s", crd.Spec.Group, crd.Spec.Names.Kind)
	}
	if len(crd.Spec.Versions) != 1 || crd.Spec.Versions[0].Name != "v1alpha1" {
		t.Fatalf("expected exactly v1alpha1")
	}
	v := crd.Spec.Versions[0]
	if v.Subresources == nil || v.Subresources.Status == nil {
		t.Fatalf("status subresource missing")
	}

	internal := &apiextensions.JSONSchemaProps{}
	if err := apiextensionsv1.Convert_v1_JSONSchemaProps_To_apiextensions_JSONSchemaProps(
		v.Schema.OpenAPIV3Schema, internal, nil); err != nil {
		t.Fatalf("convert schema: %v", err)
	}
	ss, err := structuralschema.NewStructural(internal)
	if err != nil {
		t.Fatalf("schema is not structural: %v", err)
	}
	if errs := structuralschema.ValidateStructural(field.NewPath(""), ss); len(errs) > 0 {
		t.Fatalf("structural validation errors: %v", errs)
	}
}

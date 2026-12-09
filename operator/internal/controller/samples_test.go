package controller

import (
	"os"
	"testing"

	"sigs.k8s.io/yaml"

	geoqbv1alpha1 "github.com/GeoQB/geoqb/operator/api/v1alpha1"
)

// TestSamplesParse checks that the shipped sample CRs decode into the API type
// with no unknown fields, so a typo in a sample is caught here.
func TestSamplesParse(t *testing.T) {
	cases := map[string]geoqbv1alpha1.DatabaseType{
		"geoqb_v1alpha1_geoqb.yaml":          geoqbv1alpha1.DatabaseSQLite,
		"geoqb_v1alpha1_geoqb_postgres.yaml": geoqbv1alpha1.DatabasePostgres,
	}
	for file, wantDB := range cases {
		raw, err := os.ReadFile("../../config/samples/" + file)
		if err != nil {
			t.Fatalf("read %s: %v", file, err)
		}
		g := &geoqbv1alpha1.GeoQB{}
		if err := yaml.UnmarshalStrict(raw, g); err != nil {
			t.Fatalf("decode %s: %v", file, err)
		}
		if g.Spec.Database.Type != wantDB {
			t.Errorf("%s database type = %q, want %q", file, g.Spec.Database.Type, wantDB)
		}
		if g.APIVersion != "geoqb.io/v1alpha1" || g.Kind != "GeoQB" {
			t.Errorf("%s has wrong apiVersion/kind: %s/%s", file, g.APIVersion, g.Kind)
		}
	}
}

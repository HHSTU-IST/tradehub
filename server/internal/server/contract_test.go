package server

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
	"testing"

	"github.com/HHSTU-IST/tradehub/server/internal/config"
	"github.com/gin-gonic/gin"
)

type openapiDoc struct {
	Paths map[string]map[string]json.RawMessage `json:"paths"`
}

var methods = []string{"get", "post", "put", "patch", "delete"}

func contractPath(t *testing.T) string {
	t.Helper()
	// server/internal/server -> repo root -> contracts
	return filepath.Join("..", "..", "..", "contracts", "openapi.baseline.json")
}

// openapiToGin converts "/api/cart/add/{product_id}/" to "/api/cart/add/:param/".
var pathParam = regexp.MustCompile(`\{[^}]+\}`)

// ginPathParam collapses ":product_id" etc. so both sides compare normalized.
var ginPathParam = regexp.MustCompile(`:[^:/]+`)

func openapiToGin(p string) string {
	return pathParam.ReplaceAllString(p, ":param")
}

func TestMain(m *testing.M) {
	// tests run with cwd = server/internal/server; point at the repo sqlite
	os.Setenv("SQLITE_PATH", filepath.Join("..", "..", "..", "data", "db.sqlite3"))
	os.Setenv("MEDIA_ROOT", filepath.Join("..", "..", "..", "data", "media"))
	os.Exit(m.Run())
}

func TestContractRouteCoverage(t *testing.T) {
	gin.SetMode(gin.TestMode)
	raw, err := os.ReadFile(contractPath(t))
	if err != nil {
		t.Fatalf("read contract baseline: %v", err)
	}
	var doc openapiDoc
	if err := json.Unmarshal(raw, &doc); err != nil {
		t.Fatalf("parse contract baseline: %v", err)
	}

	want := map[string]bool{}
	for p, ops := range doc.Paths {
		for _, m := range methods {
			if _, ok := ops[m]; ok {
				want[strings.ToUpper(m)+" "+openapiToGin(p)] = true
			}
		}
	}

	r, err := NewRouter(config.Load())
	if err != nil {
		t.Fatalf("new router: %v", err)
	}
	got := map[string]bool{}
	for _, info := range r.Routes() {
		path := ginPathParam.ReplaceAllString(info.Path, ":param")
		got[strings.ToUpper(info.Method)+" "+path] = true
	}

	var missing, extra []string
	// intentional contract extensions (JWT double-token endpoints)
	allowed := map[string]bool{
		"POST /api/auth/login/":   true,
		"POST /api/auth/refresh/": true,
	}
	for k := range want {
		if !got[k] {
			missing = append(missing, k)
		}
	}
	for k := range got {
		if !want[k] && !allowed[k] && !strings.HasPrefix(k, "GET /healthz") && !strings.HasPrefix(k, "GET /media/") && !strings.HasPrefix(k, "HEAD /media/") {
			extra = append(extra, k)
		}
	}
	sort.Strings(missing)
	sort.Strings(extra)

	if len(missing) > 0 {
		t.Errorf("routes missing vs contract (%d):\n  %s", len(missing), strings.Join(missing, "\n  "))
	}
	if len(extra) > 0 {
		t.Errorf("routes not in contract (%d):\n  %s", len(extra), strings.Join(extra, "\n  "))
	}
	fmt.Printf("contract baseline: %d operations, gin registered: %d\n", len(want), len(got)-1)
}

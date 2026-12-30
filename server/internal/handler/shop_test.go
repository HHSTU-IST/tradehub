package handler

import (
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/gin-gonic/gin"
)

func TestParseJSONBodyCap(t *testing.T) {
	gin.SetMode(gin.TestMode)
	run := func(body string) (map[string]any, bool) {
		c, _ := gin.CreateTestContext(httptest.NewRecorder())
		c.Request = httptest.NewRequest("POST", "/x", strings.NewReader(body))
		return parseJSONBody(c)
	}
	if _, ok := run(`{"a":1}`); !ok {
		t.Fatal("small valid body must parse")
	}
	if m, ok := run(""); !ok || len(m) != 0 {
		t.Fatal("empty body must read as an empty object")
	}
	if _, ok := run(`{"x":"` + strings.Repeat("a", 2<<20) + `"}`); ok {
		t.Fatal("body over the 1MB cap must be rejected")
	}
}

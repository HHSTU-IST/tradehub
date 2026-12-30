package middleware

import (
	"net/http/httptest"
	"testing"
	"time"

	"github.com/gin-gonic/gin"
)

func TestThrottleTripsAfterLimitPerIP(t *testing.T) {
	gin.SetMode(gin.TestMode)
	r := gin.New()
	if err := r.SetTrustedProxies(nil); err != nil {
		t.Fatal(err)
	}
	r.POST("/x", Throttle(2, time.Minute), func(c *gin.Context) { c.Status(200) })

	hit := func(ip string) int {
		req := httptest.NewRequest("POST", "/x", nil)
		req.RemoteAddr = ip + ":12345"
		w := httptest.NewRecorder()
		r.ServeHTTP(w, req)
		return w.Code
	}
	for i, want := range []int{200, 200, 429, 429} {
		if got := hit("192.0.2.1"); got != want {
			t.Fatalf("same-IP request %d: got %d, want %d", i+1, got, want)
		}
	}
	if got := hit("192.0.2.2"); got != 200 {
		t.Fatalf("different IP must not share the bucket: got %d", got)
	}
}

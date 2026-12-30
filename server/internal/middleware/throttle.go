package middleware

import (
	"net/http"
	"sync"
	"time"

	"github.com/gin-gonic/gin"
)

// Throttle allows limit requests per client IP per window, then answers 429.
// It guards the password-verifying endpoints, which are doubly exposed: the
// password KDF makes every attempt CPU-expensive (a flood vector) and every
// attempt is a free credential guess. State is per-process, like the JWT
// revocation store.
func Throttle(limit int, window time.Duration) gin.HandlerFunc {
	type slot struct {
		count int
		reset time.Time
	}
	var (
		mu    sync.Mutex
		slots = map[string]*slot{}
	)
	go func() {
		tick := time.NewTicker(window)
		defer tick.Stop()
		for range tick.C {
			now := time.Now()
			mu.Lock()
			for ip, s := range slots {
				if now.After(s.reset) {
					delete(slots, ip)
				}
			}
			mu.Unlock()
		}
	}()

	return func(c *gin.Context) {
		ip := c.ClientIP()
		mu.Lock()
		s, ok := slots[ip]
		if !ok || time.Now().After(s.reset) {
			s = &slot{reset: time.Now().Add(window)}
			slots[ip] = s
		}
		tripped := s.count >= limit
		if !tripped {
			s.count++
		}
		mu.Unlock()
		if tripped {
			c.AbortWithStatusJSON(http.StatusTooManyRequests, gin.H{
				"detail": "Too many attempts. Try again later.",
			})
			return
		}
		c.Next()
	}
}

package auth

import (
	"net/http"
	"strings"

	"github.com/gin-gonic/gin"
)

const (
	CtxUID      = "auth_uid"
	CtxUsername = "auth_username"
	CtxStaff    = "auth_staff"
	CtxJTI      = "auth_jti"
)

const RefreshCookie = "tradehub_refresh"

func bearer(c *gin.Context) string {
	h := c.GetHeader("Authorization")
	if strings.HasPrefix(h, "Bearer ") {
		return strings.TrimSpace(h[7:])
	}
	return ""
}

// Optional accepts a valid access token when present but never rejects.
func (m *Manager) Optional() gin.HandlerFunc {
	return func(c *gin.Context) {
		if raw := bearer(c); raw != "" {
			if claims, err := m.Parse(raw, "access"); err == nil {
				c.Set(CtxUID, claims.UID)
				c.Set(CtxUsername, claims.Username)
				c.Set(CtxStaff, claims.Staff)
			}
		}
		c.Next()
	}
}

// Required rejects with the contract 401 body shape.
func (m *Manager) Required() gin.HandlerFunc {
	return func(c *gin.Context) {
		claims, err := m.Parse(bearer(c), "access")
		if err != nil {
			c.AbortWithStatusJSON(http.StatusUnauthorized, gin.H{"detail": "Authentication required."})
			return
		}
		c.Set(CtxUID, claims.UID)
		c.Set(CtxUsername, claims.Username)
		c.Set(CtxStaff, claims.Staff)
		c.Next()
	}
}

func Authed(c *gin.Context) bool {
	_, ok := c.Get(CtxUID)
	return ok
}

package handler

import (
	"net/http"
	"strconv"
	"time"

	"github.com/HHSTU-IST/tradehub/server/internal/auth"
	"github.com/HHSTU-IST/tradehub/server/internal/middleware"
	"github.com/HHSTU-IST/tradehub/server/internal/service"
	"github.com/gin-gonic/gin"
)

// RegisterUsers implements the auth surface. The legacy username+password
// body flow stays supported; Bearer tokens take precedence when present.
// New in Go: POST /auth/login/ and /auth/refresh/ (JWT double token).
func RegisterUsers(api *gin.RouterGroup, svc *service.Users, jwt *auth.Manager, cookieSecure bool) {
	a := api.Group("/auth", jwt.Optional())

	body := func(c *gin.Context) (map[string]any, bool) {
		payload, ok := parseJSONBody(c)
		if !ok {
			c.JSON(400, gin.H{"detail": "Invalid JSON body."})
		}
		return payload, ok
	}
	finish := func(c *gin.Context, r service.Result) {
		setAuthCookies(c, r, jwt, cookieSecure)
		c.JSON(r.Status, r.Body)
	}

	// Credential-issuing routes share one tight bucket per IP, so splitting
	// guesses across them buys nothing. Password-revalidating data routes get
	// a separate, looser bucket: the UI reloads the address list after every
	// mutation, so a tight shared limit would lock legitimate users out of
	// their own data (and of login) mid-workflow. Both still cap the KDF cost.
	credGuard := middleware.Throttle(10, time.Minute)
	dataGuard := middleware.Throttle(30, time.Minute)

	a.POST("/register/", credGuard, func(c *gin.Context) {
		p, ok := body(c)
		if ok {
			finish(c, svc.Register(p))
		}
	})
	a.POST("/login/", credGuard, func(c *gin.Context) {
		p, ok := body(c)
		if ok {
			finish(c, svc.Login(p))
		}
	})
	a.POST("/refresh/", func(c *gin.Context) {
		raw := refreshTokenFromRequest(c)
		finish(c, svc.Refresh(raw))
	})
	a.POST("/logout/", func(c *gin.Context) {
		_, _ = body(c)
		r := svc.Logout(c)
		if r.Revoked || r.Body.(gin.H)["message"] == "Logout successful." {
			clearRefreshCookie(c, cookieSecure)
		}
		finish(c, r)
	})

	a.POST("/profile/", dataGuard, func(c *gin.Context) {
		p, ok := body(c)
		if ok {
			finish(c, svc.Profile(c, p))
		}
	})
	a.POST("/profile/update/", dataGuard, func(c *gin.Context) {
		p, ok := body(c)
		if ok {
			finish(c, svc.ProfileUpdate(c, p))
		}
	})

	a.POST("/admin/login/", credGuard, func(c *gin.Context) {
		p, ok := body(c)
		if ok {
			finish(c, svc.AdminLogin(c, p))
		}
	})
	a.GET("/admin/status/", func(c *gin.Context) { finish(c, svc.AdminStatus(c)) })
	a.POST("/admin/logout/", func(c *gin.Context) {
		_, _ = body(c)
		clearRefreshCookie(c, cookieSecure)
		finish(c, svc.AdminLogout(c))
	})

	a.POST("/scan-login/session/", func(c *gin.Context) {
		p, ok := body(c)
		if ok {
			finish(c, svc.ScanCreateSession(p))
		}
	})
	a.GET("/scan-login/status/:session_id/", func(c *gin.Context) {
		finish(c, svc.ScanStatus(c.Param("session_id"), c.Query("poll_token")))
	})
	a.POST("/scan-login/confirm/", credGuard, func(c *gin.Context) {
		p, ok := body(c)
		if ok {
			finish(c, svc.ScanConfirm(p))
		}
	})
	a.POST("/scan-login/complete/", func(c *gin.Context) {
		p, ok := body(c)
		if ok {
			finish(c, svc.ScanComplete(c, p))
		}
	})

	a.POST("/addresses/", dataGuard, func(c *gin.Context) {
		p, ok := body(c)
		if ok {
			finish(c, svc.AddressCreate(c, p))
		}
	})
	a.POST("/addresses/list/", dataGuard, func(c *gin.Context) {
		p, ok := body(c)
		if ok {
			finish(c, svc.AddressList(c, p))
		}
	})
	addrHandlers(a, svc, body, finish, dataGuard)
}

func addrHandlers(a gin.IRoutes, svc *service.Users, body func(*gin.Context) (map[string]any, bool), finish func(*gin.Context, service.Result), guard gin.HandlerFunc) {
	wrap := func(fn func(*gin.Context, int64, map[string]any) service.Result) gin.HandlerFunc {
		return func(c *gin.Context) {
			id, err := strconv.ParseInt(c.Param("address_id"), 10, 64)
			if err != nil {
				c.JSON(404, gin.H{"detail": "Not found."})
				return
			}
			p, ok := body(c)
			if ok {
				finish(c, fn(c, id, p))
			}
		}
	}
	a.POST("/addresses/:address_id/update/", guard, wrap(svc.AddressUpdate))
	a.POST("/addresses/:address_id/delete/", guard, wrap(svc.AddressDelete))
	a.POST("/addresses/:address_id/default/", guard, wrap(svc.AddressSetDefault))
}

func refreshTokenFromRequest(c *gin.Context) string {
	if ck, err := c.Request.Cookie(auth.RefreshCookie); err == nil && ck.Value != "" {
		return ck.Value
	}
	return ""
}

func setAuthCookies(c *gin.Context, r service.Result, jwt *auth.Manager, secure bool) {
	if r.Refresh == "" {
		return
	}
	cookie := &http.Cookie{
		Name:     auth.RefreshCookie,
		Value:    r.Refresh,
		Path:     "/api/auth",
		Expires:  r.RefreshExp,
		HttpOnly: true,
		Secure:   secure,
		SameSite: http.SameSiteLaxMode,
	}
	http.SetCookie(c.Writer, cookie)
}

func clearRefreshCookie(c *gin.Context, secure bool) {
	http.SetCookie(c.Writer, &http.Cookie{
		Name: auth.RefreshCookie, Value: "", Path: "/api/auth",
		MaxAge: -1, Expires: time.Unix(0, 0), HttpOnly: true, Secure: secure,
		SameSite: http.SameSiteLaxMode,
	})
}

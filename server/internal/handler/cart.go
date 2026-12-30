package handler

import (
	"github.com/HHSTU-IST/tradehub/server/internal/service"
	"github.com/HHSTU-IST/tradehub/server/internal/session"
	"github.com/gin-gonic/gin"
)

// RegisterCart covers the session-backed cart endpoints. The session store is
// finalized before the response is committed, mirroring the legacy
// SessionMiddleware.process_response runs in.
func RegisterCart(api *gin.RouterGroup, svc *service.Cart, sess *session.Manager) {
	id := func(c *gin.Context) (int64, bool) {
		pid, err := service.ParseID(c.Param("product_id"))
		if err != nil {
			c.JSON(404, gin.H{"detail": "Product not found."})
			return 0, false
		}
		return pid, true
	}

	api.GET("/cart/", func(c *gin.Context) {
		st := sess.Load(c)
		r := svc.Detail(st, c.Request.Host)
		sess.Finalize(c, st, r.Status)
		c.JSON(r.Status, r.Body)
	})
	api.POST("/cart/add/:product_id/", func(c *gin.Context) {
		st := sess.Load(c)
		payload, ok := parseJSONBody(c)
		if !ok {
			sess.Finalize(c, st, 400)
			c.JSON(400, gin.H{"detail": "Invalid JSON body."})
			return
		}
		if pid, valid := id(c); valid {
			r := svc.Add(st, pid, payload)
			sess.Finalize(c, st, r.Status)
			c.JSON(r.Status, r.Body)
		}
	})
	api.POST("/cart/remove/:product_id/", func(c *gin.Context) {
		st := sess.Load(c)
		if pid, valid := id(c); valid {
			r := svc.Remove(st, pid)
			sess.Finalize(c, st, r.Status)
			c.JSON(r.Status, r.Body)
		}
	})
	api.POST("/cart/clear/", func(c *gin.Context) {
		st := sess.Load(c)
		r := svc.Clear(st)
		sess.Finalize(c, st, r.Status)
		c.JSON(r.Status, r.Body)
	})
}

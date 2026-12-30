package handler

import (
	"github.com/HHSTU-IST/tradehub/server/internal/service"
	"github.com/HHSTU-IST/tradehub/server/internal/session"
	"github.com/gin-gonic/gin"
)

// RegisterFavorites covers the session-backed favorites endpoints.
func RegisterFavorites(api *gin.RouterGroup, svc *service.Cart, sess *session.Manager) {
	id := func(c *gin.Context) (int64, bool) {
		pid, err := service.ParseID(c.Param("product_id"))
		if err != nil {
			c.JSON(404, gin.H{"detail": "Product not found."})
			return 0, false
		}
		return pid, true
	}

	api.GET("/favorites/", func(c *gin.Context) {
		st := sess.Load(c)
		r := svc.FavoritesDetail(st, c.Request.Host)
		sess.Finalize(c, st, r.Status)
		c.JSON(r.Status, r.Body)
	})
	api.POST("/favorites/add/:product_id/", func(c *gin.Context) {
		st := sess.Load(c)
		if pid, valid := id(c); valid {
			r := svc.FavoritesAdd(st, pid)
			sess.Finalize(c, st, r.Status)
			c.JSON(r.Status, r.Body)
		}
	})
	api.POST("/favorites/remove/:product_id/", func(c *gin.Context) {
		st := sess.Load(c)
		if pid, valid := id(c); valid {
			r := svc.FavoritesRemove(st, pid)
			sess.Finalize(c, st, r.Status)
			c.JSON(r.Status, r.Body)
		}
	})
	api.POST("/favorites/toggle/:product_id/", func(c *gin.Context) {
		st := sess.Load(c)
		if pid, valid := id(c); valid {
			r := svc.FavoritesToggle(st, pid)
			sess.Finalize(c, st, r.Status)
			c.JSON(r.Status, r.Body)
		}
	})
	api.POST("/favorites/clear/", func(c *gin.Context) {
		st := sess.Load(c)
		r := svc.FavoritesClear(st)
		sess.Finalize(c, st, r.Status)
		c.JSON(r.Status, r.Body)
	})
}

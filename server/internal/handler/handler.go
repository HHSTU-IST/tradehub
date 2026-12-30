// Package handler wires the /api surface. Every route from the contract
// baseline (contracts/openapi.baseline.json) is registered here; domain
// files return 501 until their service layer lands.
package handler

import (
	"net/http"

	"github.com/HHSTU-IST/tradehub/server/internal/auth"
	"github.com/HHSTU-IST/tradehub/server/internal/service"
	"github.com/HHSTU-IST/tradehub/server/internal/session"
	"github.com/gin-gonic/gin"
	"gorm.io/gorm"
)

func RegisterAll(api *gin.RouterGroup, shop *service.Shop, users *service.Users, cart *service.Cart, orders *service.Orders, db *gorm.DB, sess *session.Manager, jwt *auth.Manager, cookieSecure bool) {
	RegisterShop(api, shop)
	RegisterCart(api, cart, sess)
	RegisterFavorites(api, cart, sess)
	RegisterOrders(api, orders, db, sess, jwt)
	RegisterUsers(api, users, jwt, cookieSecure)
}

func notImplemented(endpoint string) gin.HandlerFunc {
	return func(c *gin.Context) {
		c.JSON(http.StatusNotImplemented, gin.H{
			"detail":   "not implemented",
			"endpoint": endpoint,
		})
	}
}

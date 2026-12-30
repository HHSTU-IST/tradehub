package server

import (
	"net/http"

	"github.com/HHSTU-IST/tradehub/server/internal/auth"
	"github.com/HHSTU-IST/tradehub/server/internal/config"
	"github.com/HHSTU-IST/tradehub/server/internal/database"
	"github.com/HHSTU-IST/tradehub/server/internal/handler"
	"github.com/HHSTU-IST/tradehub/server/internal/middleware"
	"github.com/HHSTU-IST/tradehub/server/internal/service"
	"github.com/HHSTU-IST/tradehub/server/internal/session"
	"github.com/gin-gonic/gin"
)

func NewRouter(cfg *config.Config) (*gin.Engine, error) {
	db, err := database.Open(cfg)
	if err != nil {
		return nil, err
	}
	jwt := auth.NewManager(cfg.JWTSecret, cfg.JWTAccessTTL, cfg.JWTRefreshTTL)
	sess := session.NewManager(db)
	cart := service.NewCart(db)
	orders := service.NewOrders(db, cart)

	r := gin.New()
	r.Use(gin.Recovery(), gin.Logger(), middleware.CORS(cfg.CORSAllowedOrigin))

	r.GET("/healthz", func(c *gin.Context) {
		c.JSON(http.StatusOK, gin.H{"status": "ok"})
	})
	r.Static("/media", cfg.MediaRoot)

	api := r.Group("/api")
	handler.RegisterAll(api, service.NewShop(db), service.NewUsers(db, jwt, sess, cfg.CommonPasswordsPath), cart, orders, db, sess, jwt, cfg.CookieSecure)

	return r, nil
}

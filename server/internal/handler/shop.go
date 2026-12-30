package handler

import (
	"encoding/json"
	"io"
	"net/http"

	"github.com/HHSTU-IST/tradehub/server/internal/service"
	"github.com/gin-gonic/gin"
)

// parseJSONBody decodes a JSON object body; an empty body reads as an empty
// object. Size is capped because every POST route funnels through here.
func parseJSONBody(c *gin.Context) (map[string]any, bool) {
	body, err := io.ReadAll(http.MaxBytesReader(c.Writer, c.Request.Body, 1<<20))
	if err != nil || len(body) == 0 {
		return map[string]any{}, err == nil
	}
	var payload map[string]any
	if err := json.Unmarshal(body, &payload); err != nil {
		return nil, false
	}
	if payload == nil {
		payload = map[string]any{}
	}
	return payload, true
}

// RegisterShop implements the contract's shop surface.
func RegisterShop(api *gin.RouterGroup, svc *service.Shop) {
	write := func(c *gin.Context, r service.Result) {
		c.JSON(r.Status, r.Body)
	}
	host := func(c *gin.Context) string { return c.Request.Host }

	api.GET("/categories/", func(c *gin.Context) {
		write(c, svc.Categories(service.ParsePageQuery(c)))
	})
	api.GET("/products/", func(c *gin.Context) {
		write(c, svc.Products(service.ParsePageQuery(c), host(c)))
	})
	api.GET("/products/by_category/", func(c *gin.Context) {
		write(c, svc.Products(service.ParsePageQuery(c), host(c)))
	})
	api.GET("/products/new-arrivals/", func(c *gin.Context) {
		write(c, svc.NewArrivals(service.ParsePageQuery(c), host(c)))
	})
	api.GET("/products/search/", func(c *gin.Context) {
		write(c, svc.Search(service.ParsePageQuery(c), host(c)))
	})
	api.GET("/products/:product_id/comments/", func(c *gin.Context) {
		id, err := service.ParseID(c.Param("product_id"))
		if err != nil {
			c.JSON(404, gin.H{"detail": "Not found."})
			return
		}
		write(c, svc.Comments(id, service.ParsePageQuery(c)))
	})
	api.POST("/products/:product_id/comments/", func(c *gin.Context) {
		id, err := service.ParseID(c.Param("product_id"))
		if err != nil {
			c.JSON(404, gin.H{"detail": "Not found."})
			return
		}
		payload, ok := parseJSONBody(c)
		if !ok {
			c.JSON(400, gin.H{"detail": "Invalid JSON body."})
			return
		}
		write(c, svc.CreateComment(id, payload))
	})
	// registered last: gin prefers static "search"/"new-arrivals" over ":product_id"
	api.GET("/products/:product_id/", func(c *gin.Context) {
		id, err := service.ParseID(c.Param("product_id"))
		if err != nil {
			c.JSON(404, gin.H{"detail": "Not found."})
			return
		}
		write(c, svc.ProductDetail(id, host(c)))
	})
}

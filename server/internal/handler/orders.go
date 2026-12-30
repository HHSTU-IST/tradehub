package handler

import (
	"github.com/HHSTU-IST/tradehub/server/internal/auth"
	"github.com/HHSTU-IST/tradehub/server/internal/service"
	"github.com/HHSTU-IST/tradehub/server/internal/session"
	"github.com/gin-gonic/gin"
	"gorm.io/gorm"
)

// RegisterOrders covers coupons, orders, returns, and the simulated
// wechat-pay/refund flows. Every route loads the session: order
// creation clears the cart, and admin identity may live in the login
// session as well as in a Go-issued JWT.
func RegisterOrders(api *gin.RouterGroup, svc *service.Orders, db *gorm.DB, sess *session.Manager, jwt *auth.Manager) {
	o := api.Group("/orders", jwt.Optional())

	withSession := func(c *gin.Context, fn func(c *gin.Context, st *session.Store, a service.Actor) service.Result) {
		st := sess.Load(c)
		r := fn(c, st, orderActor(c, db, st))
		sess.Finalize(c, st, r.Status)
		c.JSON(r.Status, r.Body)
	}

	// coupons
	o.GET("/coupons/", func(c *gin.Context) {
		withSession(c, func(_ *gin.Context, _ *session.Store, a service.Actor) service.Result {
			return svc.CouponList(a, service.ParsePageQuery(c))
		})
	})
	o.POST("/coupons/create/", func(c *gin.Context) {
		withSession(c, func(c *gin.Context, _ *session.Store, a service.Actor) service.Result {
			payload, ok := parseJSONBody(c)
			if !ok {
				return service.Result{Status: 400, Body: gin.H{"detail": "Invalid JSON body."}}
			}
			return svc.CouponCreate(a, payload)
		})
	})
	o.POST("/coupons/validate/", func(c *gin.Context) {
		withSession(c, func(c *gin.Context, _ *session.Store, _ service.Actor) service.Result {
			payload, ok := parseJSONBody(c)
			if !ok {
				return service.Result{Status: 400, Body: gin.H{"detail": "Invalid JSON body."}}
			}
			return svc.CouponValidate(payload)
		})
	})
	o.POST("/coupons/:coupon_id/update/", func(c *gin.Context) {
		id, valid := orderPathID(c, "coupon_id")
		if !valid {
			return
		}
		withSession(c, func(c *gin.Context, _ *session.Store, a service.Actor) service.Result {
			payload, ok := parseJSONBody(c)
			if !ok {
				return service.Result{Status: 400, Body: gin.H{"detail": "Invalid JSON body."}}
			}
			return svc.CouponUpdate(a, id, payload)
		})
	})
	o.POST("/returns/:return_id/status/", func(c *gin.Context) {
		id, valid := orderPathID(c, "return_id")
		if !valid {
			return
		}
		withSession(c, func(c *gin.Context, _ *session.Store, a service.Actor) service.Result {
			payload, ok := parseJSONBody(c)
			if !ok {
				return service.Result{Status: 400, Body: gin.H{"detail": "Invalid JSON body."}}
			}
			return svc.ReturnUpdateStatus(a, id, payload)
		})
	})
	o.GET("/returns/:return_id/", func(c *gin.Context) {
		id, valid := orderPathID(c, "return_id")
		if !valid {
			return
		}
		withSession(c, func(c *gin.Context, _ *session.Store, a service.Actor) service.Result {
			return svc.ReturnDetail(a, id, service.ParsePageQuery(c))
		})
	})
	o.GET("/returns/", func(c *gin.Context) {
		withSession(c, func(c *gin.Context, _ *session.Store, a service.Actor) service.Result {
			return svc.ReturnList(a, service.ParsePageQuery(c))
		})
	})

	// orders
	o.GET("/", func(c *gin.Context) {
		withSession(c, func(c *gin.Context, _ *session.Store, a service.Actor) service.Result {
			return svc.OrderList(a, service.ParsePageQuery(c))
		})
	})
	o.POST("/create/", func(c *gin.Context) {
		withSession(c, func(c *gin.Context, st *session.Store, _ service.Actor) service.Result {
			svc.InitCart(st) // the cart is built before parsing the body
			payload, ok := parseJSONBody(c)
			if !ok {
				return service.Result{Status: 400, Body: gin.H{"detail": "Invalid JSON body."}}
			}
			return svc.OrderCreate(st, payload)
		})
	})
	o.GET("/:order_id/tracking/", func(c *gin.Context) {
		id, valid := orderPathID(c, "order_id")
		if !valid {
			return
		}
		withSession(c, func(c *gin.Context, _ *session.Store, a service.Actor) service.Result {
			return svc.OrderDetail(a, id, service.ParsePageQuery(c))
		})
	})
	o.POST("/:order_id/status/", func(c *gin.Context) {
		id, valid := orderPathID(c, "order_id")
		if !valid {
			return
		}
		withSession(c, func(c *gin.Context, _ *session.Store, a service.Actor) service.Result {
			payload, ok := parseJSONBody(c)
			if !ok {
				return service.Result{Status: 400, Body: gin.H{"detail": "Invalid JSON body."}}
			}
			return svc.OrderUpdateStatus(a, id, payload)
		})
	})
	o.GET("/:order_id/returns/", func(c *gin.Context) {
		id, valid := orderPathID(c, "order_id")
		if !valid {
			return
		}
		withSession(c, func(c *gin.Context, _ *session.Store, a service.Actor) service.Result {
			return svc.OrderReturnsList(a, id, service.ParsePageQuery(c))
		})
	})
	o.POST("/:order_id/returns/", func(c *gin.Context) {
		id, valid := orderPathID(c, "order_id")
		if !valid {
			return
		}
		withSession(c, func(c *gin.Context, _ *session.Store, a service.Actor) service.Result {
			payload, ok := parseJSONBody(c)
			if !ok {
				return service.Result{Status: 400, Body: gin.H{"detail": "Invalid JSON body."}}
			}
			return svc.OrderReturnsCreate(a, id, payload)
		})
	})
	o.POST("/:order_id/wechat-pay/create/", func(c *gin.Context) {
		id, valid := orderPathID(c, "order_id")
		if !valid {
			return
		}
		withSession(c, func(c *gin.Context, _ *session.Store, a service.Actor) service.Result {
			payload, ok := parseJSONBody(c)
			if !ok {
				payload = map[string]any{} // wechat_pay_create tolerates bad JSON
			}
			return svc.WechatPayCreate(a, id, payload)
		})
	})
	o.GET("/:order_id/wechat-pay/status/", func(c *gin.Context) {
		id, valid := orderPathID(c, "order_id")
		if !valid {
			return
		}
		withSession(c, func(c *gin.Context, _ *session.Store, a service.Actor) service.Result {
			return svc.WechatPayStatus(a, id, service.ParsePageQuery(c))
		})
	})
	o.POST("/:order_id/wechat-pay/confirm/", func(c *gin.Context) {
		id, valid := orderPathID(c, "order_id")
		if !valid {
			return
		}
		withSession(c, func(c *gin.Context, _ *session.Store, a service.Actor) service.Result {
			payload, ok := parseJSONBody(c)
			if !ok {
				return service.Result{Status: 400, Body: gin.H{"detail": "Invalid JSON body."}}
			}
			return svc.WechatPayConfirm(a, id, payload)
		})
	})
	o.POST("/:order_id/refund/create/", func(c *gin.Context) {
		id, valid := orderPathID(c, "order_id")
		if !valid {
			return
		}
		withSession(c, func(c *gin.Context, _ *session.Store, a service.Actor) service.Result {
			payload, ok := parseJSONBody(c)
			if !ok {
				return service.Result{Status: 400, Body: gin.H{"detail": "Invalid JSON body."}}
			}
			return svc.RefundCreate(a, id, payload)
		})
	})
	o.GET("/:order_id/refund/status/", func(c *gin.Context) {
		id, valid := orderPathID(c, "order_id")
		if !valid {
			return
		}
		withSession(c, func(c *gin.Context, _ *session.Store, a service.Actor) service.Result {
			return svc.RefundStatus(a, id, service.ParsePageQuery(c))
		})
	})
	o.POST("/:order_id/refund/confirm/", func(c *gin.Context) {
		id, valid := orderPathID(c, "order_id")
		if !valid {
			return
		}
		withSession(c, func(c *gin.Context, _ *session.Store, a service.Actor) service.Result {
			payload, ok := parseJSONBody(c)
			if !ok {
				return service.Result{Status: 400, Body: gin.H{"detail": "Invalid JSON body."}}
			}
			return svc.RefundConfirm(a, id, payload)
		})
	})
	// registered last: gin prefers the static "returns"/"coupons" branches
	o.GET("/:order_id/", func(c *gin.Context) {
		id, valid := orderPathID(c, "order_id")
		if !valid {
			return
		}
		withSession(c, func(c *gin.Context, _ *session.Store, a service.Actor) service.Result {
			return svc.OrderDetail(a, id, service.ParsePageQuery(c))
		})
	})
}

func orderPathID(c *gin.Context, name string) (int64, bool) {
	id, err := service.ParseID(c.Param(name))
	if err != nil {
		c.JSON(404, gin.H{"detail": "Not Found"})
		return 0, false
	}
	return id, true
}

// orderActor resolves the request principal from a Go JWT first, then from a
// login session (auth_user must still be active).
func orderActor(c *gin.Context, db *gorm.DB, st *session.Store) service.Actor {
	if _, ok := c.Get(auth.CtxUID); ok {
		staff, _ := c.Get(auth.CtxStaff)
		return service.Actor{Authed: true, Staff: staff == true}
	}
	uid, ok := st.AuthUserID()
	if !ok {
		return service.Actor{}
	}
	var row struct {
		IsActive bool
		IsStaff  bool
	}
	err := db.Raw("SELECT is_active AS is_active, is_staff AS is_staff FROM auth_user WHERE id = ?", uid).
		Scan(&row).Error
	if err != nil || !row.IsActive {
		return service.Actor{}
	}
	return service.Actor{Authed: true, Staff: row.IsStaff}
}

package service

import (
	"fmt"
	"math/big"
	"strings"
	"sync"
	"time"

	"github.com/gin-gonic/gin"
	"github.com/google/uuid"
	"gorm.io/gorm"
)

// payCache is the in-memory store used by the simulated WeChat pay/refund
// flow: orders:wechat-pay:{id} (TTL 15 min) and orders:refund:{id} (TTL 60
// min). Re-setting on confirm refreshes the TTL, like cache.set(key, s, TTL).
type payCache struct {
	mu   sync.Mutex
	data map[string]payEntry
}

type payEntry struct {
	sess     *paySession
	expireAt time.Time
}

func newPayCache() *payCache { return &payCache{data: map[string]payEntry{}} }

func (c *payCache) get(key string) *paySession {
	c.mu.Lock()
	defer c.mu.Unlock()
	e, ok := c.data[key]
	if !ok {
		return nil
	}
	if time.Now().After(e.expireAt) {
		delete(c.data, key)
		return nil
	}
	return e.sess
}

func (c *payCache) set(key string, sess *paySession, ttl time.Duration) {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.data[key] = payEntry{sess: sess, expireAt: time.Now().Add(ttl)}
}

// paySession mirrors the dict stored in payCache.
type paySession struct {
	Status      string
	OutTradeNo  string
	PrepayID    string
	CodeURL     string
	Amount      float64
	Currency    string
	Reason      string
	OutRefundNo string
	CreatedAt   time.Time
	ExpiresAt   time.Time
	PaidAt      *time.Time
	RefundedAt  *time.Time
}

const (
	payCachePrefix  = "orders:wechat-pay:"
	payTTL          = 15 * time.Minute
	refundPrefix    = "orders:refund:"
	refundTTL       = 60 * time.Minute
	paymentMethod   = "wechat_pay"
	defaultCurrency = "CNY"
)

// isoDT renders a datetime exactly like datetime.isoformat() under USE_TZ:
// microseconds only when nonzero, "+00:00" offset.
func isoDT(t time.Time) string {
	u := t.UTC()
	s := u.Format("2006-01-02T15:04:05")
	if µs := u.Nanosecond() / 1000; µs != 0 {
		s += fmt.Sprintf(".%06d", µs)
	}
	return s + "+00:00"
}

func isoDTPtr(t *time.Time) any {
	if t == nil {
		return nil
	}
	return isoDT(*t)
}

func uuidHex() string { return strings.ReplaceAll(uuid.New().String(), "-", "") }

func (s *Orders) totalCost(o *orderRow) float64 {
	var rows []orderItemRow
	sql := `SELECT oi.id, oi.product_id, p.name AS product_name,
CAST(oi.price AS TEXT) AS price, oi.quantity
FROM orders_orderitem oi JOIN shop_product p ON p.id = oi.product_id
WHERE oi.order_id = ? ORDER BY oi.id`
	if err := s.db.Raw(sql, o.ID).Scan(&rows).Error; err != nil {
		return 0
	}
	subtotal := new(big.Rat)
	for _, r := range rows {
		v, ok := decRat(r.Price)
		if !ok {
			continue
		}
		subtotal.Add(subtotal, v.Mul(v, new(big.Rat).SetInt64(r.Quantity)))
	}
	total := subtotal.Sub(subtotal, new(big.Rat).SetFloat64(o.DiscountAmount))
	if total.Cmp(new(big.Rat)) < 0 {
		return 0
	}
	return ratFloat(total)
}

func serializeWechatPayment(o *orderRow, ps *paySession) gin.H {
	return gin.H{
		"order_id": o.ID, "payment_method": paymentMethod,
		"status": ps.Status, "order_status": o.Status,
		"out_trade_no": ps.OutTradeNo, "prepay_id": ps.PrepayID, "code_url": ps.CodeURL,
		"amount": ps.Amount, "currency": ps.Currency,
		"created_at": isoDT(ps.CreatedAt), "expires_at": isoDT(ps.ExpiresAt),
		"paid_at": isoDTPtr(ps.PaidAt), "refunded_at": isoDTPtr(ps.RefundedAt),
		"out_refund_no": ps.OutRefundNo,
	}
}

func (s *Orders) serializeRefund(o *orderRow, rs *paySession) gin.H {
	return gin.H{
		"order_id": o.ID, "payment_method": paymentMethod,
		"status": rs.Status, "order_status": o.Status,
		"out_trade_no": rs.OutTradeNo, "out_refund_no": rs.OutRefundNo,
		"amount": rs.Amount, "currency": rs.Currency, "reason": rs.Reason,
		"created_at": isoDT(rs.CreatedAt), "expires_at": isoDT(rs.ExpiresAt),
		"refunded_at": isoDTPtr(rs.RefundedAt),
	}
}

// ---- wechat pay ----

func (s *Orders) WechatPayCreate(a Actor, orderID int64, payload map[string]any) Result {
	o, err := s.findOrder(orderID)
	if err != nil {
		return serverError(err)
	}
	if o == nil {
		return notFound("Order")
	}
	if r := s.accessCheck(a, o, emailProofPayload(payload)); r != nil {
		return *r
	}
	if o.Paid {
		return Result{Status: 400, Body: gin.H{"detail": "Order is already paid."}}
	}
	if o.Status != "pending" {
		return Result{Status: 400, Body: gin.H{
			"detail": "WeChat payment can only be created for pending orders."}}
	}
	key := payCachePrefix + itoa64(orderID)
	if existing := s.pay.get(key); existing != nil && existing.Status == "pending" {
		return Result{Status: 200, Body: serializeWechatPayment(o, existing)}
	}
	now := time.Now().UTC()
	sess := &paySession{
		Status:     "pending",
		OutTradeNo: fmt.Sprintf("TH%d%s", orderID, strings.ToUpper(uuidHex()[:12])),
		PrepayID:   "wx_prepay_" + uuidHex(),
		CodeURL:    "weixin://wxpay/bizpayurl?pr=" + uuidHex()[:20],
		Amount:     s.totalCost(o), Currency: defaultCurrency,
		CreatedAt: now, ExpiresAt: now.Add(payTTL),
	}
	s.pay.set(key, sess, payTTL)
	return Result{Status: 201, Body: serializeWechatPayment(o, sess)}
}

func (s *Orders) WechatPayStatus(a Actor, orderID int64, q ListQuery) Result {
	o, err := s.findOrder(orderID)
	if err != nil {
		return serverError(err)
	}
	if o == nil {
		return notFound("Order")
	}
	if r := s.accessCheck(a, o, emailProofQuery(q)); r != nil {
		return *r
	}
	if sess := s.pay.get(payCachePrefix + itoa64(orderID)); sess != nil {
		return Result{Status: 200, Body: serializeWechatPayment(o, sess)}
	}
	if o.Paid {
		return Result{Status: 200, Body: gin.H{
			"order_id": o.ID, "payment_method": paymentMethod, "status": "success",
			"order_status": o.Status, "detail": "Order has been paid.",
		}}
	}
	if strings.HasPrefix(o.StatusNote, "Refund completed") {
		return Result{Status: 200, Body: gin.H{
			"order_id": o.ID, "payment_method": paymentMethod, "status": "refunded",
			"order_status": o.Status, "detail": o.StatusNote,
		}}
	}
	return Result{Status: 200, Body: gin.H{
		"order_id": o.ID, "payment_method": paymentMethod, "status": "not_initiated",
		"order_status": o.Status, "detail": "Payment has not been initiated.",
	}}
}

func (s *Orders) WechatPayConfirm(a Actor, orderID int64, payload map[string]any) Result {
	outTradeNo := strings.TrimSpace(pyGet(payload, "out_trade_no", ""))
	if outTradeNo == "" {
		return Result{Status: 400, Body: gin.H{"out_trade_no": []string{"This field is required."}}}
	}
	o, err := s.findOrder(orderID)
	if err != nil {
		return serverError(err)
	}
	if o == nil {
		return notFound("Order")
	}
	if r := s.accessCheck(a, o, emailProofPayload(payload)); r != nil {
		return *r
	}
	key := payCachePrefix + itoa64(orderID)
	sess := s.pay.get(key)
	if sess == nil {
		return Result{Status: 400, Body: gin.H{
			"detail": "WeChat payment session not found or expired."}}
	}
	if sess.OutTradeNo != outTradeNo {
		return Result{Status: 400, Body: gin.H{
			"detail": "Invalid WeChat payment transaction number."}}
	}

	nextNote := "WeChat payment confirmed (" + outTradeNo + ")"
	sets := []string{}
	args := []any{}
	if o.Status == "pending" {
		o.Status = "paid"
		sets = append(sets, "status = ?")
		args = append(args, "paid")
	}
	if !o.Paid {
		o.Paid = true
		sets = append(sets, "paid = ?")
		args = append(args, true)
	}
	if o.StatusNote != nextNote {
		o.StatusNote = nextNote
		sets = append(sets, "status_note = ?")
		args = append(args, nextNote)
	}
	if len(sets) > 0 {
		sets = append(sets, "updated = ?")
		args = append(args, dbNow())
		args = append(args, orderID)
		note := o.StatusNote
		status := o.Status
		err := s.db.Transaction(func(tx *gorm.DB) error {
			if res := tx.Exec("UPDATE orders_order SET "+strings.Join(sets, ", ")+" WHERE id = ?", args...); res.Error != nil {
				return res.Error
			}
			res := tx.Exec(`INSERT INTO orders_orderstatushistory (order_id, status, note, created)
VALUES (?,?,?,?)`, orderID, status, note, dbNow())
			return res.Error
		})
		if err != nil {
			return serverError(err)
		}
	}
	// Mark the cache only after the durable write commits, so a failed
	// transaction never leaves the status endpoint reporting a payment
	// the order row does not have.
	if sess.Status != "success" {
		now := time.Now().UTC()
		sess.Status = "success"
		sess.PaidAt = &now
		s.pay.set(key, sess, payTTL)
	}
	return Result{Status: 200, Body: serializeWechatPayment(o, sess)}
}

// ---- refunds ----

func (s *Orders) RefundCreate(a Actor, orderID int64, payload map[string]any) Result {
	reason := strings.TrimSpace(pyGet(payload, "reason", ""))
	if reason == "" {
		return Result{Status: 400, Body: gin.H{"reason": []string{"This field is required."}}}
	}
	o, err := s.findOrder(orderID)
	if err != nil {
		return serverError(err)
	}
	if o == nil {
		return notFound("Order")
	}
	if r := s.accessCheck(a, o, emailProofPayload(payload)); r != nil {
		return *r
	}
	if !o.Paid {
		return Result{Status: 400, Body: gin.H{"detail": "Only paid orders can request a refund."}}
	}
	orderTotal := s.totalCost(o)
	amountValue := any(orderTotal)
	if v, present := payload["amount"]; present {
		amountValue = v
	}
	r, ok := decRat(amountValue)
	if !ok || r.Cmp(new(big.Rat)) <= 0 {
		return Result{Status: 400, Body: gin.H{
			"amount": []string{"Ensure this value is greater than 0."}}}
	}
	amount := ratFloat(r)
	if amount > orderTotal {
		return Result{Status: 400, Body: gin.H{
			"detail": "Refund amount cannot exceed order total amount."}}
	}
	key := refundPrefix + itoa64(orderID)
	if existing := s.pay.get(key); existing != nil {
		if existing.Status == "pending" {
			return Result{Status: 200, Body: s.serializeRefund(o, existing)}
		}
		if existing.Status == "success" {
			return Result{Status: 400, Body: gin.H{"detail": "Order has already been refunded."}}
		}
	}
	outTradeNo := fmt.Sprintf("TH%dOFFLINE", orderID)
	if ps := s.pay.get(payCachePrefix + itoa64(orderID)); ps != nil && ps.OutTradeNo != "" {
		outTradeNo = ps.OutTradeNo
	}
	now := time.Now().UTC()
	sess := &paySession{
		Status: "pending", OutTradeNo: outTradeNo,
		OutRefundNo: fmt.Sprintf("RF%d%s", orderID, strings.ToUpper(uuidHex()[:12])),
		Amount:      amount, Currency: defaultCurrency, Reason: reason,
		CreatedAt: now, ExpiresAt: now.Add(refundTTL),
	}
	s.pay.set(key, sess, refundTTL)
	return Result{Status: 201, Body: s.serializeRefund(o, sess)}
}

func (s *Orders) RefundStatus(a Actor, orderID int64, q ListQuery) Result {
	o, err := s.findOrder(orderID)
	if err != nil {
		return serverError(err)
	}
	if o == nil {
		return notFound("Order")
	}
	if r := s.accessCheck(a, o, emailProofQuery(q)); r != nil {
		return *r
	}
	if sess := s.pay.get(refundPrefix + itoa64(orderID)); sess != nil {
		return Result{Status: 200, Body: s.serializeRefund(o, sess)}
	}
	if !o.Paid && strings.HasPrefix(o.StatusNote, "Refund completed") {
		return Result{Status: 200, Body: gin.H{
			"order_id": o.ID, "payment_method": paymentMethod, "status": "success",
			"order_status": o.Status, "detail": o.StatusNote,
		}}
	}
	return Result{Status: 200, Body: gin.H{
		"order_id": o.ID, "payment_method": paymentMethod, "status": "not_initiated",
		"order_status": o.Status, "detail": "Refund has not been initiated.",
	}}
}

func (s *Orders) RefundConfirm(a Actor, orderID int64, payload map[string]any) Result {
	outRefundNo := strings.TrimSpace(pyGet(payload, "out_refund_no", ""))
	if outRefundNo == "" {
		return Result{Status: 400, Body: gin.H{"out_refund_no": []string{"This field is required."}}}
	}
	o, err := s.findOrder(orderID)
	if err != nil {
		return serverError(err)
	}
	if o == nil {
		return notFound("Order")
	}
	if r := s.accessCheck(a, o, emailProofPayload(payload)); r != nil {
		return *r
	}
	key := refundPrefix + itoa64(orderID)
	sess := s.pay.get(key)
	if sess == nil {
		return Result{Status: 400, Body: gin.H{"detail": "Refund session not found or expired."}}
	}
	if sess.OutRefundNo != outRefundNo {
		return Result{Status: 400, Body: gin.H{"detail": "Invalid refund transaction number."}}
	}

	nextNote := "Refund completed (" + outRefundNo + ")"
	sets := []string{}
	args := []any{}
	if o.Paid {
		o.Paid = false
		sets = append(sets, "paid = ?")
		args = append(args, false)
	}
	if o.StatusNote != nextNote {
		o.StatusNote = nextNote
		sets = append(sets, "status_note = ?")
		args = append(args, nextNote)
	}
	if len(sets) > 0 {
		sets = append(sets, "updated = ?")
		args = append(args, dbNow())
		args = append(args, orderID)
		note := o.StatusNote
		status := o.Status
		err := s.db.Transaction(func(tx *gorm.DB) error {
			if res := tx.Exec("UPDATE orders_order SET "+strings.Join(sets, ", ")+" WHERE id = ?", args...); res.Error != nil {
				return res.Error
			}
			res := tx.Exec(`INSERT INTO orders_orderstatushistory (order_id, status, note, created)
VALUES (?,?,?,?)`, orderID, status, note, dbNow())
			return res.Error
		})
		if err != nil {
			return serverError(err)
		}
	}
	// Cache follows the durable write, as in WechatPayConfirm.
	if sess.Status != "success" {
		now := time.Now().UTC()
		sess.Status = "success"
		sess.RefundedAt = &now
		s.pay.set(key, sess, refundTTL)
	}
	payKey := payCachePrefix + itoa64(orderID)
	if ps := s.pay.get(payKey); ps != nil {
		ps.Status = "refunded"
		now := time.Now().UTC()
		ps.RefundedAt = &now
		ps.OutRefundNo = outRefundNo
		s.pay.set(payKey, ps, payTTL)
	}
	return Result{Status: 200, Body: s.serializeRefund(o, sess)}
}

func itoa64(n int64) string { return fmt.Sprintf("%d", n) }

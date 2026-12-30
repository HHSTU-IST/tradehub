package service

import (
	"encoding/json"
	"fmt"
	"math/big"
	"strings"
	"time"

	"github.com/HHSTU-IST/tradehub/server/internal/session"
	"github.com/gin-gonic/gin"
	"gorm.io/gorm"
)

// Orders mirrors orders.api_ninja: coupon CRUD, email-proof order access,
// the order/return state machines, and the simulated WeChat pay/refund flow.
type Orders struct {
	db   *gorm.DB
	cart *Cart
	pay  *payCache
}

func NewOrders(db *gorm.DB, cart *Cart) *Orders {
	return &Orders{db: db, cart: cart, pay: newPayCache()}
}

// Actor is the authenticated request principal behind an endpoint.
type Actor struct {
	Authed bool
	Staff  bool
}

var orderStatusLabels = map[string]string{
	"pending": "Pending", "paid": "Paid", "processing": "Processing",
	"shipped": "Shipped", "delivered": "Delivered", "cancelled": "Cancelled",
}

var orderTransitions = map[string][]string{
	"pending": {"paid", "cancelled"}, "paid": {"processing", "cancelled"},
	"processing": {"shipped", "cancelled"}, "shipped": {"delivered"},
	"delivered": {}, "cancelled": {},
}

var returnStatusLabels = map[string]string{
	"requested": "Return Requested", "reviewing": "Reviewing", "approved": "Approved",
	"rejected": "Rejected", "received": "Received", "completed": "Return Completed",
	"cancelled": "Cancelled",
}

var returnTransitions = map[string][]string{
	"requested": {"reviewing", "cancelled"},
	"reviewing": {"approved", "rejected", "cancelled"},
	"approved":  {"received", "cancelled"},
	"received":  {"completed"},
	"rejected":  {}, "completed": {}, "cancelled": {},
}

var returnActiveStatuses = map[string]bool{"requested": true, "reviewing": true, "approved": true, "received": true}

func statusList(labels map[string]string, values []string) []gin.H {
	out := make([]gin.H, 0, len(values))
	for _, v := range values {
		out = append(out, gin.H{"value": v, "label": labels[v]})
	}
	return out
}

func labelsCSV(labels map[string]string, values []string) string {
	parts := make([]string, 0, len(values))
	for _, v := range values {
		parts = append(parts, labels[v])
	}
	return strings.Join(parts, ", ")
}

// ---- decimal helpers (Python Decimal semantics) ----

// decRat parses the way Decimal(str(value)) does: json numbers via their
// shortest repr, strings directly; bool/None/list -> InvalidOperation.
func decRat(v any) (*big.Rat, bool) {
	switch t := v.(type) {
	case bool:
		return nil, false
	case json.Number:
		r, ok := new(big.Rat).SetString(t.String())
		return r, ok
	}
	s := toPyStr(v)
	if v == nil {
		return nil, false // str(None) = "None" -> InvalidOperation
	}
	r, ok := new(big.Rat).SetString(s)
	return r, ok
}

// roundHalfUp2 quantizes to 2 dp with ROUND_HALF_UP like Decimal.
func roundHalfUp2(r *big.Rat) *big.Rat {
	hundred := new(big.Rat).Mul(r, big.NewRat(100, 1))
	hundred.Add(hundred, big.NewRat(1, 2))
	n := new(big.Int).Quo(hundred.Num(), hundred.Denom()) // floor for positive
	return new(big.Rat).SetFrac(n, big.NewInt(100))
}

func ratFloat(r *big.Rat) float64 {
	f, _ := r.Float64()
	return f
}

// ratDecText renders an exact decimal string like Python str(Decimal), e.g.
// 5 -> "5", 1/100 -> "0.01"; SQLite NUMERIC affinity then stores it numeric.
func ratDecText(r *big.Rat) string {
	f := new(big.Float).SetPrec(128).SetRat(r)
	return f.Text('f', -1)
}

// decStr renders str(Decimal) for a 2-dp DecimalField read back from the DB.
func decStr(f float64) string { return fmt.Sprintf("%.2f", f) }

// decQuant2 normalizes stored decimal values: numbers read back from the DB
// are quantized to the field's 2 decimal places.
func decQuant2(s string) string {
	r, ok := decRat(s)
	if !ok {
		return s
	}
	return new(big.Float).SetRat(roundHalfUp2(r)).Text('f', 2)
}

// pyStrOr mirrors str(x or ""): falsy -> "", else str(x).
func pyStrOr(v any) string {
	switch t := v.(type) {
	case nil:
		return ""
	case bool:
		if !t {
			return ""
		}
		return "True"
	case string:
		return t
	case float64:
		if t == 0 {
			return ""
		}
	}
	return toPyStr(v)
}

// dbNow returns the current time in the storage text format.
func dbNow() string { return time.Now().UTC().Format("2006-01-02 15:04:05.999999") }

// parseISODateTime accepts API datetime input loosely: ISO 8601 with or
// without offset/fraction, date-only, and naive->UTC. Returns the storage
// text or an error.
func parseISODateTime(s string) (string, bool) {
	layouts := []string{
		time.RFC3339Nano, time.RFC3339,
		"2006-01-02T15:04:05.999999", "2006-01-02T15:04:05", "2006-01-02T15:04",
		"2006-01-02 15:04:05.999999", "2006-01-02 15:04:05", "2006-01-02",
	}
	for _, l := range layouts {
		if t, err := time.Parse(l, s); err == nil {
			return t.UTC().Format("2006-01-02 15:04:05.999999"), true
		}
	}
	return "", false
}

// ---- rows ----

type couponRow struct {
	ID             int64
	Code           string
	DiscountType   string
	DiscountValue  string
	MinOrderAmount string
	Active         bool
	ValidFrom      *string
	ValidTo        *string
	UsageLimit     *int64
	UsedCount      int64
	Created        string
	Updated        string
}

type orderRow struct {
	ID             int64
	FirstName      string
	LastName       string
	Email          string
	Address        string
	PostalCode     string
	City           string
	CouponCode     string
	DiscountAmount float64
	Status         string
	StatusNote     string
	Created        string
	Updated        string
	Paid           bool
	CouponID       *int64
}

type orderItemRow struct {
	ID          int64
	ProductID   int64
	ProductName string
	Price       string
	Quantity    int64
}

type historyRow struct {
	ID      int64
	Status  string
	Note    string
	Created string
}

type returnRow struct {
	ID          int64
	OrderID     int64
	Reason      string
	Details     string
	Status      string
	StatusNote  string
	RequestedAt string
	Updated     string
}

const couponCols = `SELECT id, code, discount_type,
CAST(discount_value AS TEXT) AS discount_value, CAST(min_order_amount AS TEXT) AS min_order_amount,
active, CAST(valid_from AS TEXT) AS valid_from, CAST(valid_to AS TEXT) AS valid_to,
usage_limit, used_count, CAST(created AS TEXT) AS created, CAST(updated AS TEXT) AS updated
FROM orders_coupon `

const orderCols = `SELECT id, first_name, last_name, email, address, postal_code, city,
coupon_code, discount_amount, status, status_note,
CAST(created AS TEXT) AS created, CAST(updated AS TEXT) AS updated, paid, coupon_id
FROM orders_order `

// ---- insertable rows (GORM Create fills ID from last_insert_rowid) ----

type couponIns struct {
	ID             int64 `gorm:"primaryKey;autoIncrement"`
	Code           string
	DiscountType   string
	DiscountValue  string
	MinOrderAmount string
	Active         bool
	ValidFrom      *string
	ValidTo        *string
	UsageLimit     *int64
	UsedCount      int64
	Created        string
	Updated        string
}

func (couponIns) TableName() string { return "orders_coupon" }

type orderIns struct {
	ID             int64 `gorm:"primaryKey;autoIncrement"`
	FirstName      string
	LastName       string
	Email          string
	Address        string
	PostalCode     string
	City           string
	CouponCode     string
	DiscountAmount float64
	Status         string
	StatusNote     string
	Created        string
	Updated        string
	Paid           bool
	CouponID       *int64
}

func (orderIns) TableName() string { return "orders_order" }

type orderItemIns struct {
	ID        int64 `gorm:"primaryKey;autoIncrement"`
	OrderID   int64
	ProductID int64
	Price     float64
	Qty       int64 `gorm:"column:quantity"`
}

func (orderItemIns) TableName() string { return "orders_orderitem" }

type orderHistoryIns struct {
	ID      int64 `gorm:"primaryKey;autoIncrement"`
	OrderID int64
	Status  string
	Note    string
	Created string
}

func (orderHistoryIns) TableName() string { return "orders_orderstatushistory" }

type returnIns struct {
	ID          int64 `gorm:"primaryKey;autoIncrement"`
	Reason      string
	Details     string
	Status      string
	StatusNote  string
	RequestedAt string
	Updated     string
	OrderID     int64
}

func (returnIns) TableName() string { return "orders_returnrequest" }

type returnHistoryIns struct {
	ID              int64 `gorm:"primaryKey;autoIncrement"`
	ReturnRequestID int64
	Status          string
	Note            string
	Created         string
}

func (returnHistoryIns) TableName() string { return "orders_returnstatushistory" }

func (s *Orders) findCoupon(id int64) (*couponRow, error) {
	var rows []couponRow
	err := s.db.Raw(couponCols+"WHERE id = ?", id).Scan(&rows).Error
	if err != nil || len(rows) == 0 {
		return nil, err
	}
	return &rows[0], nil
}

func (s *Orders) findOrder(id int64) (*orderRow, error) {
	var rows []orderRow
	err := s.db.Raw(orderCols+"WHERE id = ?", id).Scan(&rows).Error
	if err != nil || len(rows) == 0 {
		return nil, err
	}
	return &rows[0], nil
}

func serializeCoupon(c *couponRow) gin.H {
	var vf, vt any
	if c.ValidFrom != nil && *c.ValidFrom != "" {
		vf = isoTime(*c.ValidFrom)
	}
	if c.ValidTo != nil && *c.ValidTo != "" {
		vt = isoTime(*c.ValidTo)
	}
	var limit any
	if c.UsageLimit != nil {
		limit = *c.UsageLimit
	}
	return gin.H{
		"id": c.ID, "code": c.Code, "discount_type": c.DiscountType,
		"discount_value": decQuant2(c.DiscountValue), "min_order_amount": decQuant2(c.MinOrderAmount),
		"active": c.Active, "valid_from": vf, "valid_to": vt,
		"usage_limit": limit, "used_count": c.UsedCount,
		"created": isoTime(c.Created), "updated": isoTime(c.Updated),
	}
}

// couponWriteBody patches a serialized coupon with the in-memory Decimal
// strings returned from create/update: newly written decimal fields
// are the unquantized input (2 dp) until the next DB read.
func couponWriteBody(body gin.H, data map[string]any) {
	for _, field := range []string{"discount_value", "min_order_amount"} {
		if r, ok := data[field].(*big.Rat); ok {
			body[field] = ratDecText(r)
		}
	}
}

func (s *Orders) orderItems(orderID int64) ([]gin.H, error) {
	var rows []orderItemRow
	sql := `SELECT oi.id, oi.product_id, p.name AS product_name,
CAST(oi.price AS TEXT) AS price, oi.quantity
FROM orders_orderitem oi JOIN shop_product p ON p.id = oi.product_id
WHERE oi.order_id = ? ORDER BY oi.id`
	if err := s.db.Raw(sql, orderID).Scan(&rows).Error; err != nil {
		return nil, err
	}
	items := make([]gin.H, 0, len(rows))
	for _, r := range rows {
		qty := new(big.Rat).SetInt64(r.Quantity)
		price, ok := decRat(r.Price)
		if !ok {
			price = new(big.Rat)
		}
		total := new(big.Rat).Mul(price, qty)
		items = append(items, gin.H{
			"id": r.ID, "product_id": r.ProductID, "product_name": r.ProductName,
			"price": decQuant2(r.Price), "quantity": r.Quantity, "total_price": ratFloat(total),
		})
	}
	return items, nil
}

func (s *Orders) orderHistory(orderID int64) ([]gin.H, error) {
	var rows []historyRow
	sql := `SELECT id, status, note, CAST(created AS TEXT) AS created
FROM orders_orderstatushistory WHERE order_id = ? ORDER BY created, id`
	if err := s.db.Raw(sql, orderID).Scan(&rows).Error; err != nil {
		return nil, err
	}
	out := make([]gin.H, 0, len(rows))
	for _, r := range rows {
		out = append(out, gin.H{
			"id": r.ID, "status": r.Status, "status_display": orderStatusLabels[r.Status],
			"note": r.Note, "created": isoTime(r.Created),
		})
	}
	return out, nil
}

func (s *Orders) returnHistory(returnID int64) ([]gin.H, error) {
	var rows []historyRow
	sql := `SELECT id, status, note, CAST(created AS TEXT) AS created
FROM orders_returnstatushistory WHERE return_request_id = ? ORDER BY created, id`
	if err := s.db.Raw(sql, returnID).Scan(&rows).Error; err != nil {
		return nil, err
	}
	out := make([]gin.H, 0, len(rows))
	for _, r := range rows {
		out = append(out, gin.H{
			"id": r.ID, "status": r.Status, "status_display": returnStatusLabels[r.Status],
			"note": r.Note, "created": isoTime(r.Created),
		})
	}
	return out, nil
}

func (s *Orders) serializeReturn(r *returnRow) (gin.H, error) {
	history, err := s.returnHistory(r.ID)
	if err != nil {
		return nil, err
	}
	return gin.H{
		"id": r.ID, "order_id": r.OrderID, "reason": r.Reason, "details": r.Details,
		"status": r.Status, "status_display": returnStatusLabels[r.Status],
		"status_note":  r.StatusNote,
		"requested_at": isoTime(r.RequestedAt), "updated": isoTime(r.Updated),
		"available_next_statuses": statusList(returnStatusLabels, returnTransitions[r.Status]),
		"status_history":          history,
	}, nil
}

func (s *Orders) orderReturns(orderID int64) ([]gin.H, error) {
	var rows []returnRow
	sql := `SELECT id, order_id, reason, details, status, status_note,
CAST(requested_at AS TEXT) AS requested_at, CAST(updated AS TEXT) AS updated
FROM orders_returnrequest WHERE order_id = ? ORDER BY requested_at DESC, id ASC`
	if err := s.db.Raw(sql, orderID).Scan(&rows).Error; err != nil {
		return nil, err
	}
	out := make([]gin.H, 0, len(rows))
	for i := range rows {
		d, err := s.serializeReturn(&rows[i])
		if err != nil {
			return nil, err
		}
		out = append(out, d)
	}
	return out, nil
}

// serializeOrder implements _order_to_dict (subtotal/total via exact Decimal).
func (s *Orders) serializeOrder(o *orderRow) (gin.H, error) {
	items, err := s.orderItems(o.ID)
	if err != nil {
		return nil, err
	}
	history, err := s.orderHistory(o.ID)
	if err != nil {
		return nil, err
	}
	returns, err := s.orderReturns(o.ID)
	if err != nil {
		return nil, err
	}
	subtotal := new(big.Rat)
	for _, it := range items {
		r, _ := new(big.Rat).SetString(it["price"].(string))
		q := new(big.Rat).SetInt64(it["quantity"].(int64))
		subtotal.Add(subtotal, r.Mul(r, q))
	}
	discount := new(big.Rat).SetFloat64(o.DiscountAmount)
	total := new(big.Rat).Sub(subtotal, discount)
	if total.Cmp(new(big.Rat)) < 0 {
		total = new(big.Rat)
	}
	return gin.H{
		"id": o.ID, "first_name": o.FirstName, "last_name": o.LastName, "email": o.Email,
		"address": o.Address, "postal_code": o.PostalCode, "city": o.City,
		"status": o.Status, "status_display": orderStatusLabels[o.Status],
		"status_note":             o.StatusNote,
		"available_next_statuses": statusList(orderStatusLabels, orderTransitions[o.Status]),
		"paid":                    o.Paid, "created": isoTime(o.Created), "updated": isoTime(o.Updated),
		"items": items, "status_history": history, "return_requests": returns,
		"subtotal_cost": ratFloat(subtotal), "discount_amount": ratFloat(discount),
		"coupon_code": o.CouponCode, "total_cost": ratFloat(total),
	}, nil
}

func notFound(model string) Result {
	return Result{Status: 404, Body: gin.H{"detail": "Not Found: No " + model + " matches the given query."}}
}

func accessDenied() Result {
	return Result{Status: 404, Body: gin.H{"detail": "Not Found"}}
}

func (s *Orders) requireAdmin(a Actor) *Result {
	if !a.Authed {
		return &Result{Status: 401, Body: gin.H{"detail": "Authentication required."}}
	}
	if !a.Staff {
		return &Result{Status: 403, Body: gin.H{"detail": "Admin access required."}}
	}
	return nil
}

// emailProofFor: query params for GET bodies, payload for POST bodies.
func emailProofQuery(q ListQuery) string { return strings.TrimSpace(q.Get("email")) }

func emailProofPayload(payload map[string]any) string {
	raw, present := payload["email"]
	if !present {
		return ""
	}
	return strings.TrimSpace(pyStrOr(raw))
}

func (s *Orders) accessCheck(a Actor, o *orderRow, proof string) *Result {
	if a.Staff {
		return nil
	}
	if proof == "" || !strings.EqualFold(o.Email, proof) {
		r := accessDenied()
		return &r
	}
	return nil
}

// ---- coupons ----

func (s *Orders) CouponList(a Actor, q ListQuery) Result {
	sql := couponCols
	if !a.Staff {
		sql += "WHERE active = 1 "
	}
	sql += "ORDER BY created DESC, id ASC"
	var rows []couponRow
	if err := s.db.Raw(sql).Scan(&rows).Error; err != nil {
		return serverError(err)
	}
	out := make([]gin.H, 0, len(rows))
	for i := range rows {
		out = append(out, serializeCoupon(&rows[i]))
	}
	return Result{Status: 200, Body: out}
}

// validateCouponPayload mirrors _validate_coupon_payload; "present" uses
// key-presence (Python has_field), values keep Python str()/int() semantics.
func (s *Orders) validateCouponPayload(payload map[string]any, partial bool, instance *couponRow) (map[string]any, gin.H) {
	errors := gin.H{}
	data := map[string]any{}
	has := func(k string) bool { _, ok := payload[k]; return ok }

	if has("code") || !partial {
		raw := ""
		if v, ok := payload["code"]; ok {
			raw = toPyStr(v)
		}
		code := strings.ToUpper(strings.TrimSpace(raw))
		if code == "" {
			errors["code"] = []string{"This field is required."}
		} else {
			sql := "SELECT COUNT(*) FROM orders_coupon WHERE LOWER(code) = LOWER(?)"
			args := []any{code}
			if instance != nil {
				sql += " AND id != ?"
				args = append(args, instance.ID)
			}
			var n int64
			s.db.Raw(sql, args...).Scan(&n)
			if n > 0 {
				errors["code"] = []string{"Coupon code already exists."}
			}
			data["code"] = code
		}
	}

	discountType := ""
	if has("discount_type") || !partial {
		v, _ := payload["discount_type"].(string)
		if v != "percent" && v != "fixed" {
			errors["discount_type"] = []string{"Invalid discount type."}
		} else {
			discountType = v
			data["discount_type"] = v
		}
	}

	if has("discount_value") || !partial {
		r, ok := decRat(payload["discount_value"])
		if !ok {
			errors["discount_value"] = []string{"A valid decimal is required."}
		} else if r.Cmp(new(big.Rat)) <= 0 {
			errors["discount_value"] = []string{"Ensure this value is greater than 0."}
		} else {
			data["discount_value"] = r
		}
	}

	if has("min_order_amount") || !partial {
		v := any("0.00")
		if _, present := payload["min_order_amount"]; present {
			v = payload["min_order_amount"]
		}
		r, ok := decRat(v)
		if !ok {
			errors["min_order_amount"] = []string{"A valid decimal is required."}
		} else if r.Cmp(new(big.Rat)) < 0 {
			errors["min_order_amount"] = []string{"Ensure this value is greater than or equal to 0."}
		} else {
			data["min_order_amount"] = r
		}
	}

	if has("active") || !partial {
		v, present := payload["active"]
		if !present {
			v = true
		}
		b, ok := v.(bool)
		if !ok {
			errors["active"] = []string{"A valid boolean is required."}
		} else {
			data["active"] = b
		}
	}

	if has("usage_limit") || !partial {
		v, present := payload["usage_limit"]
		if !present {
			v = nil
		}
		if v == nil || v == "" {
			data["usage_limit"] = nil
		} else if n, ok := toPyInt(v); ok {
			if n <= 0 {
				errors["usage_limit"] = []string{"Ensure this value is greater than 0."}
			} else {
				limit := int64(n)
				data["usage_limit"] = &limit
			}
		} else {
			errors["usage_limit"] = []string{"A valid integer is required."}
		}
	}

	parseDT := func(field string) (*string, bool) {
		v, present := payload[field]
		if !present {
			v = nil
		}
		if v == nil || v == "" {
			return nil, true
		}
		sv, ok := v.(string)
		if !ok {
			errors[field] = []string{"Datetime must be a string."}
			return nil, false
		}
		parsed, ok := parseISODateTime(sv)
		if !ok {
			errors[field] = []string{"Datetime has wrong format."}
			return nil, false
		}
		return &parsed, true
	}
	if has("valid_from") || !partial {
		if v, ok := parseDT("valid_from"); ok {
			data["valid_from"] = v
		}
	}
	if has("valid_to") || !partial {
		if v, ok := parseDT("valid_to"); ok {
			data["valid_to"] = v
		}
	}

	// cross-field checks against effective (post-merge) values
	effType := discountType
	if _, set := data["discount_type"]; !set && instance != nil {
		effType = instance.DiscountType
	}
	effValue, hasValue := data["discount_value"]
	if !hasValue && instance != nil {
		if r, ok := decRat(instance.DiscountValue); ok {
			effValue = r
			hasValue = true
		}
	}
	if ev, ok := effValue.(*big.Rat); ok && effType == "percent" &&
		ev.Cmp(big.NewRat(100, 1)) > 0 {
		errors["discount_value"] = []string{"Percent discount cannot exceed 100."}
	}

	pair := func(field string, inst *string) *string {
		if v, set := data[field]; set {
			return v.(*string)
		}
		return inst
	}
	var instFrom, instTo *string
	if instance != nil {
		instFrom, instTo = instance.ValidFrom, instance.ValidTo
	}
	vf := pair("valid_from", instFrom)
	vt := pair("valid_to", instTo)
	if vf != nil && vt != nil && *vf >= *vt {
		errors["valid_to"] = []string{"valid_to must be later than valid_from."}
	}

	if len(errors) > 0 {
		return nil, errors
	}
	return data, nil
}

func (s *Orders) CouponCreate(a Actor, payload map[string]any) Result {
	if err := s.requireAdmin(a); err != nil {
		return *err
	}
	data, errors := s.validateCouponPayload(payload, false, nil)
	if errors != nil {
		return Result{Status: 400, Body: errors}
	}
	now := dbNow()
	code, _ := data["code"].(string)
	dv, _ := data["discount_value"].(*big.Rat)
	mo, _ := data["min_order_amount"].(*big.Rat)
	active, _ := data["active"].(bool)
	limit, _ := data["usage_limit"].(*int64)
	vf, _ := data["valid_from"].(*string)
	vt, _ := data["valid_to"].(*string)
	cp := couponIns{
		Code: code, DiscountType: data["discount_type"].(string),
		DiscountValue: ratDecText(dv), MinOrderAmount: ratDecText(mo),
		Active: active, ValidFrom: vf, ValidTo: vt, UsageLimit: limit,
		Created: now, Updated: now,
	}
	if err := s.db.Create(&cp).Error; err != nil {
		return serverError(err)
	}
	c, err := s.findCoupon(cp.ID)
	if err != nil {
		return serverError(err)
	}
	body := serializeCoupon(c)
	couponWriteBody(body, data)
	return Result{Status: 201, Body: body}
}

func (s *Orders) CouponUpdate(a Actor, id int64, payload map[string]any) Result {
	if err := s.requireAdmin(a); err != nil {
		return *err
	}
	coupon, err := s.findCoupon(id)
	if err != nil {
		return serverError(err)
	}
	if coupon == nil {
		return notFound("Coupon")
	}
	data, errors := s.validateCouponPayload(payload, true, coupon)
	if errors != nil {
		return Result{Status: 400, Body: errors}
	}
	if len(data) > 0 {
		cols := []string{"code", "discount_type", "discount_value", "min_order_amount",
			"active", "valid_from", "valid_to", "usage_limit"}
		sets := make([]string, 0, len(cols)+1)
		args := make([]any, 0, len(cols)+2)
		for _, k := range cols {
			v, set := data[k]
			if !set {
				continue
			}
			if r, ok := v.(*big.Rat); ok {
				v = ratDecText(r)
			}
			sets = append(sets, k+" = ?")
			args = append(args, v)
		}
		sets = append(sets, "updated = ?")
		args = append(args, dbNow(), id)
		if res := s.db.Exec("UPDATE orders_coupon SET "+strings.Join(sets, ", ")+" WHERE id = ?", args...); res.Error != nil {
			return serverError(res.Error)
		}
	}
	fresh, err := s.findCoupon(id)
	if err != nil {
		return serverError(err)
	}
	body := serializeCoupon(fresh)
	couponWriteBody(body, data)
	return Result{Status: 200, Body: body}
}

func (s *Orders) CouponValidate(payload map[string]any) Result {
	code := pyGet(payload, "code", "")
	amount, ok := decRat(func() any {
		v, present := payload["amount"]
		if !present {
			return nil
		}
		return v
	}())
	if strings.TrimSpace(code) == "" {
		return Result{Status: 400, Body: gin.H{"valid": false, "detail": "Coupon code is required."}}
	}
	if !ok || amount.Cmp(new(big.Rat)) <= 0 {
		return Result{Status: 400, Body: gin.H{"amount": []string{"Ensure this value is greater than 0."}}}
	}
	coupon, discount, msg := s.evaluateCoupon(code, amount)
	if coupon == nil {
		return Result{Status: 400, Body: gin.H{"valid": false, "detail": msg}}
	}
	final := new(big.Rat).Sub(amount, discount)
	if final.Cmp(new(big.Rat)) < 0 {
		final = new(big.Rat)
	}
	return Result{Status: 200, Body: gin.H{
		"valid": true, "coupon": serializeCoupon(coupon),
		"discount_amount": ratFloat(discount), "final_amount": ratFloat(final),
	}}
}

// evaluateCoupon mirrors _evaluate_coupon: returns the coupon plus an exact
// 2-dp discount, or nil with the verbatim error message.
func (s *Orders) evaluateCoupon(code string, amount *big.Rat) (*couponRow, *big.Rat, string) {
	normalized := strings.ToUpper(strings.TrimSpace(code))
	if normalized == "" {
		return nil, new(big.Rat), "Coupon code is required."
	}
	var rows []couponRow
	err := s.db.Raw(couponCols+"WHERE LOWER(code) = LOWER(?)", normalized).Scan(&rows).Error
	if err != nil {
		return nil, new(big.Rat), "Coupon not found."
	}
	if len(rows) == 0 {
		return nil, new(big.Rat), "Coupon not found."
	}
	c := &rows[0]
	if !c.Active {
		return nil, new(big.Rat), "Coupon is inactive."
	}
	now := dbNow()
	if c.ValidFrom != nil && *c.ValidFrom != "" && *c.ValidFrom > now {
		return nil, new(big.Rat), "Coupon is not active yet."
	}
	if c.ValidTo != nil && *c.ValidTo != "" && *c.ValidTo < now {
		return nil, new(big.Rat), "Coupon has expired."
	}
	if c.UsageLimit != nil && c.UsedCount >= *c.UsageLimit {
		return nil, new(big.Rat), "Coupon usage limit has been reached."
	}
	minAmtRat, ok := decRat(c.MinOrderAmount)
	minAmt := new(big.Rat)
	if ok {
		minAmt = minAmtRat
	}
	if amount.Cmp(minAmt) < 0 {
		return nil, new(big.Rat),
			fmt.Sprintf("Order amount must be at least %s to use this coupon.", decQuant2(c.MinOrderAmount))
	}
	discount := s.discountAmount(c, amount)
	if discount.Cmp(new(big.Rat)) <= 0 {
		return nil, new(big.Rat), "Coupon discount amount is invalid."
	}
	return c, discount, ""
}

func (s *Orders) discountAmount(c *couponRow, amount *big.Rat) *big.Rat {
	if amount.Cmp(new(big.Rat)) <= 0 {
		return new(big.Rat)
	}
	var discount *big.Rat
	v, ok := decRat(c.DiscountValue)
	if !ok {
		v = new(big.Rat)
	}
	if c.DiscountType == "percent" {
		discount = new(big.Rat).Quo(new(big.Rat).Mul(amount, v), big.NewRat(100, 1))
	} else {
		discount = v
	}
	if discount.Cmp(amount) > 0 {
		discount = new(big.Rat).Set(amount)
	}
	return roundHalfUp2(discount)
}

// pyGet mirrors str(payload.get(k, missing)).
func pyGet(payload map[string]any, k, missing string) string {
	if v, ok := payload[k]; ok {
		return toPyStr(v)
	}
	return missing
}

func pyGetRaw(payload map[string]any, k string) (any, bool) {
	v, ok := payload[k]
	return v, ok
}

// ---- orders ----

func inTransitions(table map[string][]string, from, to string) bool {
	for _, v := range table[from] {
		if v == to {
			return true
		}
	}
	return false
}

func transitionError(labels map[string]string, table map[string][]string, from string) Result {
	next := labelsCSV(labels, table[from])
	if next == "" {
		next = "none"
	}
	return Result{Status: 400, Body: gin.H{"status": fmt.Sprintf("Invalid status transition from '%s'. Next allowed statuses: %s.", labels[from], next)}}
}

// InitCart reproduces Cart(request) in order_create: the falsy-session write
// happens before payload parsing, so even a 400 response persists the session.
func (s *Orders) InitCart(st *session.Store) { getCart(st) }

func (s *Orders) OrderCreate(st *session.Store, payload map[string]any) Result {
	fields := []string{"first_name", "last_name", "email", "address", "postal_code", "city"}
	errors := gin.H{}
	cleaned := map[string]string{}
	for _, f := range fields {
		v := strings.TrimSpace(pyGet(payload, f, ""))
		if v == "" {
			errors[f] = []string{"This field is required."}
		} else {
			cleaned[f] = v
		}
	}
	if len(errors) > 0 {
		return Result{Status: 400, Body: errors}
	}

	entries := s.cart.Materialize(st)
	if len(entries) == 0 {
		return Result{Status: 400, Body: gin.H{"detail": "Cart is empty."}}
	}
	var unavailable []string
	for _, e := range entries {
		if !e.Available {
			unavailable = append(unavailable, e.Name)
		}
	}
	if len(unavailable) > 0 {
		return Result{Status: 400, Body: gin.H{
			"detail": "Products are no longer available: " + strings.Join(unavailable, ", ") + ".",
		}}
	}

	couponCode := strings.TrimSpace(pyGet(payload, "coupon_code", ""))
	total := new(big.Rat)
	for _, e := range entries {
		total.Add(total, new(big.Rat).Mul(e.Price, new(big.Rat).SetInt64(e.Qty)))
	}
	var coupon *couponRow
	discount := new(big.Rat)
	if couponCode != "" {
		var msg string
		coupon, discount, msg = s.evaluateCoupon(couponCode, total)
		if coupon == nil {
			return Result{Status: 400, Body: gin.H{"detail": msg}}
		}
	}

	errLimit := fmt.Errorf("coupon-limit")
	var orderID int64
	now := dbNow()
	err := s.db.Transaction(func(tx *gorm.DB) error {
		if coupon != nil {
			if coupon.UsageLimit != nil {
				res := tx.Exec(`UPDATE orders_coupon SET used_count = used_count + 1, updated = ?
WHERE id = ? AND used_count < usage_limit`, now, coupon.ID)
				if res.Error != nil {
					return res.Error
				}
				if res.RowsAffected == 0 {
					return errLimit
				}
			} else {
				if res := tx.Exec(`UPDATE orders_coupon SET used_count = used_count + 1, updated = ?
WHERE id = ?`, now, coupon.ID); res.Error != nil {
					return res.Error
				}
			}
		}
		var couponID *int64
		couponCodeCol := ""
		if coupon != nil {
			cid := coupon.ID
			couponID = &cid
			couponCodeCol = coupon.Code
		}
		ord := orderIns{
			FirstName: cleaned["first_name"], LastName: cleaned["last_name"], Email: cleaned["email"],
			Address: cleaned["address"], PostalCode: cleaned["postal_code"], City: cleaned["city"],
			CouponCode: couponCodeCol, DiscountAmount: ratFloat(discount),
			Status: "pending", Created: now, Updated: now, CouponID: couponID,
		}
		if err := tx.Create(&ord).Error; err != nil {
			return err
		}
		orderID = ord.ID
		if err := tx.Create(&orderHistoryIns{OrderID: orderID, Status: "pending",
			Note: "Order created", Created: now}).Error; err != nil {
			return err
		}
		for _, e := range entries {
			if err := tx.Create(&orderItemIns{OrderID: orderID, ProductID: e.ProductID,
				Price: ratFloat(e.Price), Qty: e.Qty}).Error; err != nil {
				return err
			}
		}
		return nil
	})
	if err == errLimit {
		return Result{Status: 400, Body: gin.H{"detail": "Coupon usage limit has been reached."}}
	}
	if err != nil {
		return serverError(err)
	}

	// cart.clear(): the key always exists after Materialize's getCart init
	st.Delete(cartID)

	o, err := s.findOrder(orderID)
	if err != nil {
		return serverError(err)
	}
	body, err := s.serializeOrder(o)
	if err != nil {
		return serverError(err)
	}
	return Result{Status: 201, Body: body}
}

func (s *Orders) OrderList(a Actor, q ListQuery) Result {
	email := strings.TrimSpace(q.Get("email"))
	where := ""
	var args []any
	if !a.Staff {
		if email == "" {
			return Result{Status: 400, Body: gin.H{
				"email": []string{"This field is required unless you are an admin."}}}
		}
	}
	if email != "" {
		where = "WHERE LOWER(email) = LOWER(?)"
		args = append(args, email)
	}
	var rows []orderRow
	if err := s.db.Raw(orderCols+where+" ORDER BY created DESC, id ASC", args...).Scan(&rows).Error; err != nil {
		return serverError(err)
	}
	out := make([]gin.H, 0, len(rows))
	for i := range rows {
		body, err := s.serializeOrder(&rows[i])
		if err != nil {
			return serverError(err)
		}
		out = append(out, body)
	}
	return Result{Status: 200, Body: out}
}

func (s *Orders) OrderDetail(a Actor, id int64, q ListQuery) Result {
	o, err := s.findOrder(id)
	if err != nil {
		return serverError(err)
	}
	if o == nil {
		return notFound("Order")
	}
	if r := s.accessCheck(a, o, emailProofQuery(q)); r != nil {
		return *r
	}
	body, err := s.serializeOrder(o)
	if err != nil {
		return serverError(err)
	}
	return Result{Status: 200, Body: body}
}

var paidStatuses = map[string]bool{"paid": true, "processing": true, "shipped": true, "delivered": true}

func (s *Orders) OrderUpdateStatus(a Actor, id int64, payload map[string]any) Result {
	if r := s.requireAdmin(a); r != nil {
		return *r
	}
	o, err := s.findOrder(id)
	if err != nil {
		return serverError(err)
	}
	if o == nil {
		return notFound("Order")
	}
	newStatus, isStr := payload["status"].(string)
	if !isStr || orderStatusLabels[newStatus] == "" {
		return Result{Status: 400, Body: gin.H{"status": []string{"This field is required."}}}
	}
	if newStatus != o.Status && !inTransitions(orderTransitions, o.Status, newStatus) {
		return transitionError(orderStatusLabels, orderTransitions, o.Status)
	}
	note := pyGet(payload, "note", "")
	changed := gin.H{}
	if o.Status != newStatus {
		changed["status"] = newStatus
	}
	if o.StatusNote != note {
		changed["status_note"] = note
	}
	nextPaid := paidStatuses[newStatus]
	if o.Paid != nextPaid {
		changed["paid"] = nextPaid
	}
	if len(changed) > 0 {
		sets := []string{}
		args := []any{}
		for _, col := range []string{"status", "status_note", "paid"} {
			if v, ok := changed[col]; ok {
				sets = append(sets, col+" = ?")
				args = append(args, v)
			}
		}
		sets = append(sets, "updated = ?")
		args = append(args, dbNow(), id)
		if res := s.db.Exec("UPDATE orders_order SET "+strings.Join(sets, ", ")+" WHERE id = ?", args...); res.Error != nil {
			return serverError(res.Error)
		}
		if r := s.db.Exec(`INSERT INTO orders_orderstatushistory (order_id, status, note, created)
VALUES (?,?,?,?)`, id, newStatus, note, dbNow()); r.Error != nil {
			return serverError(r.Error)
		}
	}
	fresh, err := s.findOrder(id)
	if err != nil {
		return serverError(err)
	}
	body, err := s.serializeOrder(fresh)
	if err != nil {
		return serverError(err)
	}
	return Result{Status: 200, Body: body}
}

// ---- returns ----

const returnCols = `SELECT id, order_id, reason, details, status, status_note,
CAST(requested_at AS TEXT) AS requested_at, CAST(updated AS TEXT) AS updated
FROM orders_returnrequest `

// returnJoinCols mirrors returnCols for queries where "id"/"order_id" would be
// ambiguous against the joined orders_order table.
const returnJoinCols = `SELECT r.id, r.order_id, r.reason, r.details, r.status, r.status_note,
CAST(r.requested_at AS TEXT) AS requested_at, CAST(r.updated AS TEXT) AS updated
FROM orders_returnrequest r `

func (s *Orders) findReturn(id int64) (*returnRow, error) {
	var rows []returnRow
	err := s.db.Raw(returnCols+"WHERE id = ?", id).Scan(&rows).Error
	if err != nil || len(rows) == 0 {
		return nil, err
	}
	return &rows[0], nil
}

func (s *Orders) OrderReturnsList(a Actor, orderID int64, q ListQuery) Result {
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
	out, err := s.orderReturns(orderID)
	if err != nil {
		return serverError(err)
	}
	return Result{Status: 200, Body: out}
}

func (s *Orders) OrderReturnsCreate(a Actor, orderID int64, payload map[string]any) Result {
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
	if o.Status != "delivered" {
		return Result{Status: 400, Body: gin.H{
			"detail": "Returns can only be requested for delivered orders."}}
	}
	placeholders := ""
	args := []any{orderID}
	for st := range returnActiveStatuses {
		if placeholders != "" {
			placeholders += ","
		}
		placeholders += "?"
		args = append(args, st)
	}
	var active int64
	if err := s.db.Raw("SELECT COUNT(*) FROM orders_returnrequest WHERE order_id = ? AND status IN ("+placeholders+")", args...).Scan(&active).Error; err != nil {
		return serverError(err)
	}
	if active > 0 {
		return Result{Status: 400, Body: gin.H{
			"detail": "There is already an active return request for this order."}}
	}
	reason := strings.TrimSpace(pyGet(payload, "reason", ""))
	details := strings.TrimSpace(pyGet(payload, "details", ""))
	if reason == "" {
		return Result{Status: 400, Body: gin.H{"reason": []string{"This field is required."}}}
	}
	now := dbNow()
	req := returnIns{Reason: reason, Details: details, Status: "requested",
		StatusNote: "Return requested", RequestedAt: now, Updated: now, OrderID: orderID}
	if err := s.db.Create(&req).Error; err != nil {
		return serverError(err)
	}
	id := req.ID
	if err := s.db.Create(&returnHistoryIns{ReturnRequestID: id, Status: "requested",
		Note: reason, Created: now}).Error; err != nil {
		return serverError(err)
	}
	row, err := s.findReturn(id)
	if err != nil {
		return serverError(err)
	}
	body, err := s.serializeReturn(row)
	if err != nil {
		return serverError(err)
	}
	return Result{Status: 201, Body: body}
}

func (s *Orders) ReturnList(a Actor, q ListQuery) Result {
	email := strings.TrimSpace(q.Get("email"))
	where := []string{}
	args := []any{}
	if !a.Staff && email == "" {
		return Result{Status: 400, Body: gin.H{
			"email": []string{"This field is required unless you are an admin."}}}
	}
	if email != "" {
		where = append(where, "LOWER(o.email) = LOWER(?)")
		args = append(args, email)
	}
	if oid := q.Get("order_id"); oid != "" {
		n, err := ParseID(oid)
		if err != nil {
			return serverError(err)
		}
		where = append(where, "r.order_id = ?")
		args = append(args, n)
	}
	sql := returnJoinCols + "JOIN orders_order o ON o.id = r.order_id "
	if len(where) > 0 {
		sql += "WHERE " + strings.Join(where, " AND ") + " "
	}
	sql += "ORDER BY r.requested_at DESC, r.id ASC"
	var rows []returnRow
	if err := s.db.Raw(sql, args...).Scan(&rows).Error; err != nil {
		return serverError(err)
	}
	out := make([]gin.H, 0, len(rows))
	for i := range rows {
		body, err := s.serializeReturn(&rows[i])
		if err != nil {
			return serverError(err)
		}
		out = append(out, body)
	}
	return Result{Status: 200, Body: out}
}

func (s *Orders) ReturnDetail(a Actor, id int64, q ListQuery) Result {
	row, err := s.findReturn(id)
	if err != nil {
		return serverError(err)
	}
	if row == nil {
		return notFound("ReturnRequest")
	}
	o, err := s.findOrder(row.OrderID)
	if err != nil {
		return serverError(err)
	}
	if r := s.accessCheck(a, o, emailProofQuery(q)); r != nil {
		return *r
	}
	body, err := s.serializeReturn(row)
	if err != nil {
		return serverError(err)
	}
	return Result{Status: 200, Body: body}
}

func (s *Orders) ReturnUpdateStatus(a Actor, id int64, payload map[string]any) Result {
	if r := s.requireAdmin(a); r != nil {
		return *r
	}
	row, err := s.findReturn(id)
	if err != nil {
		return serverError(err)
	}
	if row == nil {
		return notFound("ReturnRequest")
	}
	newStatus, isStr := payload["status"].(string)
	if !isStr || returnStatusLabels[newStatus] == "" {
		return Result{Status: 400, Body: gin.H{"status": []string{"This field is required."}}}
	}
	if newStatus != row.Status && !inTransitions(returnTransitions, row.Status, newStatus) {
		next := labelsCSV(returnStatusLabels, returnTransitions[row.Status])
		if next == "" {
			next = "none"
		}
		return Result{Status: 400, Body: gin.H{"status": fmt.Sprintf(
			"Invalid return status transition from '%s'. Next allowed statuses: %s.",
			returnStatusLabels[row.Status], next)}}
	}
	note := pyGet(payload, "note", "")
	changed := 0
	if row.Status != newStatus {
		changed++
	}
	if row.StatusNote != note {
		changed++
	}
	if changed > 0 {
		if res := s.db.Exec(`UPDATE orders_returnrequest SET status = ?, status_note = ?, updated = ?
WHERE id = ?`, newStatus, note, dbNow(), id); res.Error != nil {
			return serverError(res.Error)
		}
		if r := s.db.Exec(`INSERT INTO orders_returnstatushistory (return_request_id, status, note, created)
VALUES (?,?,?,?)`, id, newStatus, note, dbNow()); r.Error != nil {
			return serverError(r.Error)
		}
	}
	fresh, err := s.findReturn(id)
	if err != nil {
		return serverError(err)
	}
	body, err := s.serializeReturn(fresh)
	if err != nil {
		return serverError(err)
	}
	return Result{Status: 200, Body: body}
}

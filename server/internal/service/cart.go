package service

import (
	"encoding/json"
	"fmt"
	"math/big"
	"strings"

	"github.com/HHSTU-IST/tradehub/server/internal/session"
	"github.com/gin-gonic/gin"
	"gorm.io/gorm"
)

// Session-backed cart and favorites, mirroring cart.cart.Cart and
// favorites.favorites.Favorites. Both __init__ methods write through
// SessionBase.__setitem__, which marks the session modified: even a plain
// GET creates the session row and cookie on a fresh browser.
const (
	cartID      = "cart"      // settings.CART_SESSION_ID
	favoritesID = "favorites" // settings.FAVORITES_SESSION_ID
	notFoundMsg = "Product not found."
)

type Cart struct {
	db *gorm.DB
}

func NewCart(db *gorm.DB) *Cart { return &Cart{db: db} }

type sessionProduct struct {
	ID          int64
	Name        string
	Slug        string
	Description string
	Price       float64
	Image       string
	Available   bool
}

func (p *sessionProduct) imageURL(host string) any {
	if p.Image == "" {
		return nil
	}
	return "http://" + host + "/media/" + strings.TrimPrefix(p.Image, "/")
}

func (s *Cart) findProduct(id int64, availableOnly bool) (*sessionProduct, error) {
	sql := "SELECT id, name, slug, description, price, image, available FROM shop_product WHERE id = ?"
	if availableOnly {
		sql += " AND available = 1"
	}
	var p sessionProduct
	err := s.db.Raw(sql, id).Scan(&p).Error
	if err != nil {
		return nil, err
	}
	if p.ID == 0 {
		return nil, nil
	}
	return &p, nil
}

// getCart mirrors Cart.__init__ + add's session writes: a missing or falsy
// entry is replaced by a fresh empty object and written back (modified=True).
func getCart(st *session.Store) *session.Object {
	if v, ok := st.Data.Get(cartID); ok {
		if obj, ok := v.(*session.Object); ok && obj.Len() > 0 {
			return obj
		}
	}
	obj := session.NewObject()
	st.Set(cartID, obj)
	return obj
}

// storedPrice renders str(Decimal(price)) the way Python stores it in the
// session: integral DB reals come back as "N.0", otherwise shortest form.
func storedPrice(product *sessionProduct) string {
	s := fmt.Sprintf("%g", product.Price)
	if !strings.ContainsAny(s, ".eE") {
		s += ".0"
	}
	return s
}

func entryObject(v any) (*session.Object, bool) {
	o, ok := v.(*session.Object)
	return o, ok
}

func entryText(entry *session.Object, key string) string {
	v, ok := entry.Get(key)
	if !ok {
		return ""
	}
	switch t := v.(type) {
	case string:
		return t
	case json.Number:
		return t.String()
	}
	return ""
}

func entryQty(entry *session.Object) int64 {
	v, ok := entry.Get("quantity")
	if !ok {
		return 0
	}
	n, _ := session.Int64(v)
	return n
}

// ---- cart endpoints ----

func (s *Cart) Detail(st *session.Store, host string) Result {
	cart := getCart(st)
	items, stale := s.cartItems(cart, host)
	if stale.Len() > 0 {
		for _, k := range stale.Keys() {
			cart.Delete(k)
		}
		st.Set(cartID, cart)
	}
	return Result{Status: 200, Body: gin.H{
		"items":          items,
		"total_price":    s.totalPrice(cart),
		"total_quantity": cartQuantity(cart),
	}}
}

// totalPrice mirrors Cart.get_total_price: sums all stored entries exactly as
// Decimal arithmetic (big.Rat), including stale ones like Python does.
func (s *Cart) totalPrice(cart *session.Object) float64 {
	sum := new(big.Rat)
	for _, k := range cart.Keys() {
		v, _ := cart.Get(k)
		entry, ok := entryObject(v)
		if !ok {
			continue
		}
		r, ok := new(big.Rat).SetString(entryText(entry, "price"))
		if !ok {
			continue
		}
		qty := entryQty(entry)
		sum.Add(sum, r.Mul(r, new(big.Rat).SetInt64(qty)))
	}
	f, _ := sum.Float64()
	return f
}

func cartQuantity(cart *session.Object) int64 {
	var n int64
	for _, k := range cart.Keys() {
		if v, ok := cart.Get(k); ok {
			if entry, ok := entryObject(v); ok {
				n += entryQty(entry)
			}
		}
	}
	return n
}

// cartItems yields item dicts for surviving products in session insertion
// order; the second return lists keys whose product no longer exists.
func (s *Cart) cartItems(cart *session.Object, host string) ([]gin.H, *session.Object) {
	items := []gin.H{}
	stale := session.NewObject()
	if cart.Len() == 0 {
		return items, stale
	}
	ids := make([]any, 0, cart.Len())
	for _, k := range cart.Keys() {
		if id, err := ParseID(k); err == nil {
			ids = append(ids, id)
		}
	}
	products := map[int64]*sessionProduct{}
	if len(ids) > 0 {
		var rows []sessionProduct
		q := "SELECT id, name, slug, description, price, image, available FROM shop_product WHERE id IN (" +
			placeholders(len(ids)) + ")"
		if err := s.db.Raw(q, ids...).Scan(&rows).Error; err != nil {
			return items, stale
		}
		for i := range rows {
			products[rows[i].ID] = &rows[i]
		}
	}
	for _, k := range cart.Keys() {
		id, perr := ParseID(k)
		p, alive := products[id]
		v, _ := cart.Get(k)
		entry, isObj := entryObject(v)
		if perr != nil || !alive || !isObj {
			stale.Set(k, true)
			continue
		}
		r, ok := new(big.Rat).SetString(entryText(entry, "price"))
		if !ok {
			continue
		}
		qty := entryQty(entry)
		total := new(big.Rat).Mul(r, new(big.Rat).SetInt64(qty))
		pf, _ := r.Float64()
		tf, _ := total.Float64()
		items = append(items, gin.H{
			"id": p.ID, "product_id": p.ID, "name": p.Name, "image": p.imageURL(host),
			"price": pf, "quantity": qty, "total_price": tf,
		})
	}
	return items, stale
}

func (s *Cart) Add(st *session.Store, productID int64, payload map[string]any) Result {
	quantity, ok := pyQuantity(payload, "quantity")
	if !ok {
		return Result{Status: 400, Body: gin.H{"quantity": []string{"A valid integer is required."}}}
	}
	if quantity < 1 {
		return Result{Status: 400, Body: gin.H{"quantity": []string{"Ensure this value is greater than or equal to 1."}}}
	}
	override, valid := pyOverride(payload)
	if !valid {
		return Result{Status: 400, Body: gin.H{"override": []string{"A valid boolean is required."}}}
	}

	product, err := s.findProduct(productID, true)
	if err != nil {
		return serverError(err)
	}
	if product == nil {
		return Result{Status: 404, Body: gin.H{"detail": notFoundMsg}}
	}

	cart := getCart(st)
	pid := fmt.Sprintf("%d", product.ID)
	var e *session.Object
	if v, exists := cart.Get(pid); exists {
		obj, isObj := entryObject(v)
		if !isObj {
			obj = session.NewObject()
			cart.Set(pid, obj)
		}
		e = obj
	} else {
		e = session.NewObject()
		e.Set("quantity", json.Number("0"))
		e.Set("price", storedPrice(product))
		cart.Set(pid, e)
	}
	cur := entryQty(e)
	if override {
		cur = quantity
	} else {
		cur += quantity
	}
	e.Set("quantity", json.Number(fmt.Sprintf("%d", cur)))
	st.Set(cartID, cart)
	return Result{Status: 200, Body: gin.H{"message": "Product added to cart"}}
}

// pyQuantity mirrors payload.get("quantity", 1) then int(): absent key -> 1,
// explicit null -> TypeError (400), floats truncate, int strings parse.
func pyQuantity(payload map[string]any, key string) (int64, bool) {
	raw, present := payload[key]
	if !present {
		return 1, true
	}
	n, ok := toPyInt(raw)
	return int64(n), ok
}

func pyOverride(payload map[string]any) (bool, bool) {
	raw, present := payload["override"]
	if !present {
		return false, true
	}
	b, ok := raw.(bool)
	return b, ok
}

func (s *Cart) Remove(st *session.Store, productID int64) Result {
	product, err := s.findProduct(productID, false)
	if err != nil {
		return serverError(err)
	}
	if product == nil {
		return Result{Status: 404, Body: gin.H{"detail": notFoundMsg}}
	}
	cart := getCart(st)
	if cart.Delete(fmt.Sprintf("%d", product.ID)) {
		st.Set(cartID, cart)
	}
	return Result{Status: 200, Body: gin.H{"message": "Product removed from cart"}}
}

func (s *Cart) Clear(st *session.Store) Result {
	getCart(st) // init side effects first, like Cart(request) then clear()
	st.Delete(cartID)
	return Result{Status: 200, Body: gin.H{"message": "Cart cleared"}}
}

// ---- favorites endpoints ----

// favoritesInit mirrors Favorites.__init__: only a missing key (None) writes
// an empty list back; an existing empty list is left untouched.
func favoritesInit(st *session.Store) []string {
	v, ok := st.Data.Get(favoritesID)
	if !ok {
		st.Set(favoritesID, []any{})
		return []string{}
	}
	if arr, ok := v.([]any); ok {
		out := make([]string, 0, len(arr))
		for _, it := range arr {
			if s, ok := it.(string); ok {
				out = append(out, s)
			}
		}
		return out
	}
	return []string{}
}

func (s *Cart) saveFavorites(st *session.Store, ids []string) {
	arr := make([]any, len(ids))
	for i, id := range ids {
		arr[i] = id
	}
	st.Set(favoritesID, arr)
}

func (s *Cart) FavoritesDetail(st *session.Store, host string) Result {
	ids := favoritesInit(st)
	items := []gin.H{}
	if len(ids) > 0 {
		args := make([]any, len(ids))
		for i, id := range ids {
			args[i] = id
		}
		q := "SELECT id, name, slug, description, price, image, available FROM shop_product WHERE id IN (" +
			placeholders(len(ids)) + ") AND available = 1"
		var rows []sessionProduct
		if err := s.db.Raw(q, args...).Scan(&rows).Error; err != nil {
			return serverError(err)
		}
		byID := map[string]*sessionProduct{}
		for i := range rows {
			byID[fmt.Sprintf("%d", rows[i].ID)] = &rows[i]
		}
		for _, id := range ids {
			if p, ok := byID[id]; ok {
				items = append(items, gin.H{
					"id": p.ID, "name": p.Name, "description": p.Description,
					"price": p.Price, "image": p.imageURL(host),
				})
			}
		}
	}
	productIDs := make([]int64, 0, len(items))
	for _, it := range items {
		productIDs = append(productIDs, it["id"].(int64))
	}
	return Result{Status: 200, Body: gin.H{
		"items": items, "product_ids": productIDs, "total_quantity": len(items),
	}}
}

func (s *Cart) FavoritesAdd(st *session.Store, productID int64) Result {
	product, err := s.findProduct(productID, true)
	if err != nil {
		return serverError(err)
	}
	if product == nil {
		return Result{Status: 404, Body: gin.H{"detail": notFoundMsg}}
	}
	ids := favoritesInit(st)
	pid := fmt.Sprintf("%d", product.ID)
	if !containsStr(ids, pid) {
		s.saveFavorites(st, append(ids, pid))
	}
	return Result{Status: 200, Body: gin.H{
		"message": "Product added to favorites", "product_id": product.ID, "is_favorite": true,
	}}
}

func (s *Cart) FavoritesRemove(st *session.Store, productID int64) Result {
	product, err := s.findProduct(productID, false)
	if err != nil {
		return serverError(err)
	}
	if product == nil {
		return Result{Status: 404, Body: gin.H{"detail": notFoundMsg}}
	}
	ids := favoritesInit(st)
	pid := fmt.Sprintf("%d", product.ID)
	if idx := indexOfStr(ids, pid); idx >= 0 {
		s.saveFavorites(st, append(ids[:idx:idx], ids[idx+1:]...))
	}
	return Result{Status: 200, Body: gin.H{
		"message": "Product removed from favorites", "product_id": product.ID, "is_favorite": false,
	}}
}

func (s *Cart) FavoritesToggle(st *session.Store, productID int64) Result {
	product, err := s.findProduct(productID, true)
	if err != nil {
		return serverError(err)
	}
	if product == nil {
		return Result{Status: 404, Body: gin.H{"detail": notFoundMsg}}
	}
	ids := favoritesInit(st)
	pid := fmt.Sprintf("%d", product.ID)
	added := true
	if idx := indexOfStr(ids, pid); idx >= 0 {
		s.saveFavorites(st, append(ids[:idx:idx], ids[idx+1:]...))
		added = false
	} else {
		s.saveFavorites(st, append(ids, pid))
	}
	message := "Product removed from favorites"
	if added {
		message = "Product added to favorites"
	}
	return Result{Status: 200, Body: gin.H{
		"message": message, "product_id": product.ID, "is_favorite": added,
	}}
}

func (s *Cart) FavoritesClear(st *session.Store) Result {
	favoritesInit(st)
	st.Delete(favoritesID)
	return Result{Status: 200, Body: gin.H{"message": "Favorites cleared"}}
}

func placeholders(n int) string { return strings.TrimSuffix(strings.Repeat("?,", n), ",") }

// CartEntry is a materialized cart line: product facts joined with the
// session-stored price/quantity, exact decimal preserved via big.Rat.
type CartEntry struct {
	ProductID int64
	Name      string
	Available bool
	PriceStr  string
	Price     *big.Rat
	Qty       int64
}

// Materialize mirrors list(Cart(request)) in order_create: purge stale keys
// (persisting the session), yield live entries in insertion order.
func (s *Cart) Materialize(st *session.Store) []CartEntry {
	cart := getCart(st)
	_, stale := s.cartItems(cart, "")
	if stale.Len() > 0 {
		for _, k := range stale.Keys() {
			cart.Delete(k)
		}
		st.Set(cartID, cart)
	}
	entries := []CartEntry{}
	if cart.Len() == 0 {
		return entries
	}
	ids := make([]any, 0, cart.Len())
	for _, k := range cart.Keys() {
		if id, err := ParseID(k); err == nil {
			ids = append(ids, id)
		}
	}
	products := map[int64]*sessionProduct{}
	if len(ids) > 0 {
		var rows []sessionProduct
		q := "SELECT id, name, slug, description, price, image, available FROM shop_product WHERE id IN (" +
			placeholders(len(ids)) + ")"
		if err := s.db.Raw(q, ids...).Scan(&rows).Error; err != nil {
			return entries
		}
		for i := range rows {
			products[rows[i].ID] = &rows[i]
		}
	}
	for _, k := range cart.Keys() {
		id, err := ParseID(k)
		p, alive := products[id]
		v, _ := cart.Get(k)
		entry, isObj := entryObject(v)
		if err != nil || !alive || !isObj {
			continue
		}
		priceStr := entryText(entry, "price")
		r, ok := new(big.Rat).SetString(priceStr)
		if !ok {
			continue
		}
		entries = append(entries, CartEntry{
			ProductID: p.ID, Name: p.Name, Available: p.Available,
			PriceStr: priceStr, Price: r, Qty: entryQty(entry),
		})
	}
	return entries
}

func containsStr(xs []string, x string) bool { return indexOfStr(xs, x) >= 0 }

func indexOfStr(xs []string, x string) int {
	for i, v := range xs {
		if v == x {
			return i
		}
	}
	return -1
}

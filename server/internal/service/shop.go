package service

import (
	"fmt"
	"log"
	"math"
	"strconv"
	"strings"
	"time"

	"github.com/HHSTU-IST/tradehub/server/internal/model"
	"github.com/gin-gonic/gin"
	"gorm.io/gorm"
)

type Shop struct {
	db *gorm.DB
}

func NewShop(db *gorm.DB) *Shop { return &Shop{db: db} }

type Result struct {
	Status int
	Body   any
	// JWT side-effects consumed by the handler layer.
	Access     string
	Refresh    string
	RefreshExp time.Time
	RevokeJTI  string
	Revoked    bool
}

func detail(msg string) Result {
	return Result{Status: 400, Body: gin.H{"detail": msg}}
}

func serverError(err error) Result {
	log.Printf("internal error: %v", err)
	return Result{Status: 500, Body: gin.H{"detail": "Internal server error."}}
}

const paidStatusList = "'paid','processing','shipped','delivered'"

// baseProductSQL is the shared product listing query: available products
// with public-comment aggregates and sold counts over paid-stage orders.
const baseProductSQL = `
FROM shop_product p
JOIN shop_category c ON c.id = p.category_id
LEFT JOIN (
  SELECT product_id, COUNT(*) AS comment_count, AVG(rating) AS average_rating
  FROM shop_productcomment WHERE is_public = 1 GROUP BY product_id
) pc ON pc.product_id = p.id
LEFT JOIN (
  SELECT oi.product_id AS pid, SUM(oi.quantity) AS sold_count
  FROM orders_orderitem oi JOIN orders_order o ON o.id = oi.order_id
  WHERE o.status IN (` + paidStatusList + `) GROUP BY oi.product_id
) sc ON sc.pid = p.id
`

const productSelectSQL = `
SELECT p.id, p.name, p.slug, p.category_id, c.name AS category_name,
       p.image, p.description, p.price, p.available,
       CAST(p.created AS TEXT) AS created, CAST(p.updated AS TEXT) AS updated,
       COALESCE(pc.comment_count, 0) AS comment_count,
       pc.average_rating AS average_rating,
       COALESCE(sc.sold_count, 0) AS sold_count
` + baseProductSQL

type productRow struct {
	ID            int64
	Name          string
	Slug          string
	CategoryID    int64
	CategoryName  string
	Image         string
	Description   string
	Price         float64
	Available     bool
	Created       string
	Updated       string
	CommentCount  int64
	AverageRating *float64
	SoldCount     int64
}

func (r *productRow) toDict(host string) gin.H {
	var imageURL any
	if r.Image != "" {
		imageURL = "http://" + host + "/media/" + strings.TrimPrefix(r.Image, "/")
	}
	var avg any
	if r.AverageRating != nil {
		avg = round2(*r.AverageRating)
	}
	return gin.H{
		"id":             r.ID,
		"name":           r.Name,
		"slug":           r.Slug,
		"category":       r.CategoryID,
		"category_name":  r.CategoryName,
		"image":          imageURL,
		"image_url":      imageURL,
		"description":    r.Description,
		"price":          fmt.Sprintf("%.2f", r.Price),
		"comment_count":  r.CommentCount,
		"sold_count":     r.SoldCount,
		"average_rating": avg,
		"available":      r.Available,
		"created":        isoTime(r.Created),
		"updated":        isoTime(r.Updated),
	}
}

func validDecimal(s string) (float64, bool) {
	v, err := strconv.ParseFloat(s, 64)
	if err != nil || math.IsNaN(v) || math.IsInf(v, 0) {
		return 0, false
	}
	return v, true
}

type filterError struct{ msg string }

// applyProductFilters mirrors _apply_product_filters: returns where-clauses,
// bound args and the ORDER BY tail, or a 400 message.
func applyProductFilters(q ListQuery) (where []string, args []any, orderBy string, ferr *filterError) {
	category := q.Get("category")
	if category != "" {
		where = append(where, "c.slug = ?")
		args = append(args, category)
	}
	if search := strings.TrimSpace(q.Get("search")); search != "" {
		like := "%" + search + "%"
		where = append(where, keywordClause)
		args = append(args, like, like, like)
	}
	minRaw, maxRaw := q.Get("min_price"), q.Get("max_price")
	var minP, maxP float64
	var hasMin, hasMax bool
	if minRaw != "" {
		v, ok := validDecimal(minRaw)
		if !ok {
			return nil, nil, "", &filterError{"Query parameter 'min_price' must be a valid decimal."}
		}
		if v < 0 {
			return nil, nil, "", &filterError{"Query parameter 'min_price' must be >= 0."}
		}
		minP, hasMin = v, true
		where = append(where, "p.price >= ?")
		args = append(args, minP)
	}
	if maxRaw != "" {
		v, ok := validDecimal(maxRaw)
		if !ok {
			return nil, nil, "", &filterError{"Query parameter 'max_price' must be a valid decimal."}
		}
		if v < 0 {
			return nil, nil, "", &filterError{"Query parameter 'max_price' must be >= 0."}
		}
		maxP, hasMax = v, true
		where = append(where, "p.price <= ?")
		args = append(args, maxP)
	}
	if hasMin && hasMax && minP > maxP {
		return nil, nil, "", &filterError{"Query parameter 'min_price' must be <= 'max_price'."}
	}
	if ce := q.Get("coupon_eligible"); ce != "" {
		var want bool
		switch strings.ToLower(strings.TrimSpace(ce)) {
		case "1", "true", "yes", "y", "on":
			want = true
		case "0", "false", "no", "n", "off":
			want = false
		default:
			return nil, nil, "", &filterError{"Query parameter 'coupon_eligible' must be a boolean (true/false)."}
		}
		now := time.Now().UTC().Format("2006-01-02 15:04:05.999999")
		exists := `EXISTS (SELECT 1 FROM orders_coupon cc
    WHERE cc.active = 1
      AND (cc.valid_from IS NULL OR cc.valid_from <= ?)
      AND (cc.valid_to IS NULL OR cc.valid_to >= ?)
      AND (cc.usage_limit IS NULL OR cc.used_count < cc.usage_limit)
      AND cc.min_order_amount <= p.price)`
		if !want {
			exists = "NOT " + exists
		}
		where = append(where, exists)
		args = append(args, now, now)
	}

	orderBy = "p.created DESC, p.id DESC"
	if ordering := q.Get("ordering"); ordering != "" {
		trimmed := strings.TrimLeft(ordering, "-")
		col, known := map[string]string{"price": "p.price", "created": "p.created", "sold_count": "sold_count"}[trimmed]
		if known {
			dir := "ASC"
			if strings.HasPrefix(ordering, "-") {
				dir = "DESC"
			}
			orderBy = col + " " + dir + ", p.id " + dir
		}
	}
	return where, args, orderBy, nil
}

const keywordClause = "(p.name LIKE ? COLLATE NOCASE OR p.description LIKE ? COLLATE NOCASE OR c.name LIKE ? COLLATE NOCASE)"

type ListQuery struct {
	Path     string
	RawQuery string
	values   map[string]string
	order    []string
}

func (q ListQuery) Get(key string) string { return q.values[key] }

func (s *Shop) paginate(where []string, args []any, orderBy string, q ListQuery, host string, selectSQL string) Result {
	clause := ""
	if len(where) > 0 {
		clause = " WHERE p.available = 1 AND " + strings.Join(where, " AND ")
	} else {
		clause = " WHERE p.available = 1"
	}
	var count int64
	if err := s.db.Raw("SELECT COUNT(*)"+baseProductSQL+clause, args...).Scan(&count).Error; err != nil {
		return serverError(err)
	}
	q = q.clampPage(count)
	rows := make([]gin.H, 0)
	var productRows []productRow
	sql := selectSQL + clause + " ORDER BY " + orderBy + " LIMIT ? OFFSET ?"
	if err := s.db.Raw(sql, append(args, pageSize, (q.page()-1)*pageSize)...).Scan(&productRows).Error; err != nil {
		return serverError(err)
	}
	for i := range productRows {
		rows = append(rows, productRows[i].toDict(host))
	}
	return s.envelope(count, q, rows)
}

const pageSize = 20

func (q ListQuery) page() int {
	n, err := strconv.Atoi(q.Get("page"))
	if err != nil || n <= 0 {
		return 1
	}
	return n
}

func (s *Shop) envelope(count int64, q ListQuery, results []gin.H) Result {
	// callers clamp the page via clampPage before slicing and here.
	page := q.page()
	numPages := int(math.Ceil(float64(count) / pageSize))
	if numPages < 1 {
		numPages = 1
	}
	var next, prev any
	if page < numPages {
		next = pageURL(q.Path, q.RawQuery, page+1)
	}
	if page > 1 {
		prev = pageURL(q.Path, q.RawQuery, page-1)
	}
	return Result{Status: 200, Body: gin.H{
		"count": count, "next": next, "previous": prev, "results": results,
	}}
}

// clampPage matches Paginator.get_page: invalid or oversized pages collapse
// to the nearest valid page before slicing.
func (q ListQuery) clampPage(count int64) ListQuery {
	numPages := int(math.Ceil(float64(count) / pageSize))
	if numPages < 1 {
		numPages = 1
	}
	page := q.page()
	if page > numPages {
		page = numPages
	}
	q.values["page"] = strconv.Itoa(page)
	return q
}

func (s *Shop) Products(q ListQuery, host string) Result {
	where, args, orderBy, ferr := applyProductFilters(q)
	if ferr != nil {
		return detail(ferr.msg)
	}
	return s.paginate(where, args, orderBy, q, host, productSelectSQL)
}

func (s *Shop) NewArrivals(q ListQuery, host string) Result {
	limitRaw := q.Get("limit")
	if limitRaw == "" {
		limitRaw = "8"
	}
	limit, err := strconv.Atoi(limitRaw)
	if err != nil {
		return detail("Query parameter 'limit' must be an integer.")
	}
	if limit <= 0 || limit > 50 {
		return detail("Query parameter 'limit' must be between 1 and 50.")
	}
	var productRows []productRow
	sql := productSelectSQL + " WHERE p.available = 1 ORDER BY p.created DESC, p.id DESC LIMIT ?"
	if err := s.db.Raw(sql, limit).Scan(&productRows).Error; err != nil {
		return serverError(err)
	}
	results := make([]gin.H, 0, len(productRows))
	for i := range productRows {
		results = append(results, productRows[i].toDict(host))
	}
	return Result{Status: 200, Body: results}
}

func (s *Shop) Search(q ListQuery, host string) Result {
	keyword := strings.TrimSpace(q.Get("q"))
	if keyword == "" {
		return detail("Query parameter 'q' is required.")
	}
	where, args, orderBy, ferr := applyProductFilters(q)
	if ferr != nil {
		return detail(ferr.msg)
	}
	like := "%" + keyword + "%"
	where = append([]string{keywordClause}, where...)
	args = append([]any{like, like, like}, args...)
	return s.paginate(where, args, orderBy, q, host, productSelectSQL)
}

func (s *Shop) ProductDetail(id int64, host string) Result {
	var row productRow
	err := s.db.Raw(productSelectSQL+" WHERE p.available = 1 AND p.id = ?", id).Scan(&row).Error
	if err != nil {
		return serverError(err)
	}
	if row.ID == 0 {
		return Result{Status: 404, Body: gin.H{"detail": "Not found."}}
	}
	return Result{Status: 200, Body: row.toDict(host)}
}

type catRow struct {
	ID           int64
	Name         string
	Slug         string
	ProductCount int64
}

func (s *Shop) Categories(q ListQuery) Result {
	var count int64
	if err := s.db.Raw("SELECT COUNT(*) FROM shop_category").Scan(&count).Error; err != nil {
		return serverError(err)
	}
	q = q.clampPage(count)
	var rows []catRow
	sql := `SELECT c.id, c.name, c.slug,
  (SELECT COUNT(*) FROM shop_product p WHERE p.category_id = c.id AND p.available = 1) AS product_count
  FROM shop_category c ORDER BY c.name, c.id LIMIT ? OFFSET ?`
	if err := s.db.Raw(sql, pageSize, (q.page()-1)*pageSize).Scan(&rows).Error; err != nil {
		return serverError(err)
	}
	results := make([]gin.H, 0, len(rows))
	for _, r := range rows {
		results = append(results, gin.H{"id": r.ID, "name": r.Name, "slug": r.Slug, "product_count": r.ProductCount})
	}
	return s.envelope(count, q, results)
}

type commentRow struct {
	ID         int64
	ProductID  int64
	AuthorName string
	Rating     int
	Content    string
	Created    string
}

func commentDict(r commentRow) gin.H {
	return gin.H{
		"id": r.ID, "product_id": r.ProductID, "author_name": r.AuthorName,
		"rating": r.Rating, "content": r.Content, "created": isoTime(r.Created),
	}
}

func (s *Shop) productAvailable(id int64) (bool, error) {
	var n int64
	err := s.db.Raw("SELECT COUNT(*) FROM shop_product WHERE id = ? AND available = 1", id).Scan(&n).Error
	return n > 0, err
}

func (s *Shop) Comments(productID int64, q ListQuery) Result {
	ok, err := s.productAvailable(productID)
	if err != nil {
		return serverError(err)
	}
	if !ok {
		return Result{Status: 404, Body: gin.H{"detail": "Not found."}}
	}
	var count int64
	if err := s.db.Raw("SELECT COUNT(*) FROM shop_productcomment WHERE product_id = ? AND is_public = 1", productID).Scan(&count).Error; err != nil {
		return serverError(err)
	}
	q = q.clampPage(count)
	var rows []commentRow
	sql := `SELECT id, product_id, author_name, rating, content, CAST(created AS TEXT) AS created
FROM shop_productcomment WHERE product_id = ? AND is_public = 1
ORDER BY created DESC, id DESC LIMIT ? OFFSET ?`
	if err := s.db.Raw(sql, productID, pageSize, (q.page()-1)*pageSize).Scan(&rows).Error; err != nil {
		return serverError(err)
	}
	results := make([]gin.H, 0, len(rows))
	for _, r := range rows {
		results = append(results, commentDict(r))
	}
	return s.envelope(count, q, results)
}

func toPyStr(v any) string {
	switch t := v.(type) {
	case string:
		return t
	case float64:
		if t == math.Trunc(t) && math.Abs(t) < 1e15 {
			return strconv.FormatInt(int64(t), 10)
		}
		return strconv.FormatFloat(t, 'g', -1, 64)
	case bool:
		return map[bool]string{true: "True", false: "False"}[t]
	case nil:
		return "None"
	default:
		return fmt.Sprintf("%v", t)
	}
}

// toPyInt coerces a JSON value to int: truncates floats, parses plain
// integer strings, rejects floats-in-strings and everything else.
func toPyInt(v any) (int, bool) {
	switch t := v.(type) {
	case float64:
		return int(t), true
	case bool:
		if t {
			return 1, true
		}
		return 0, true
	case string:
		n, err := strconv.Atoi(strings.TrimSpace(t))
		if err != nil {
			return 0, false
		}
		return n, true
	default:
		return 0, false
	}
}

func (s *Shop) CreateComment(productID int64, payload map[string]any) Result {
	ok, err := s.productAvailable(productID)
	if err != nil {
		return serverError(err)
	}
	if !ok {
		return Result{Status: 404, Body: gin.H{"detail": "Not found."}}
	}
	verrs := gin.H{}
	// Strict string coercion of a payload field: absent key -> "", explicit
	// null -> "None". Mirror that exactly.
	pyGet := func(payload map[string]any, key, missing string) string {
		if v, ok := payload[key]; ok {
			return toPyStr(v)
		}
		return missing
	}
	author := strings.TrimSpace(pyGet(payload, "author_name", ""))
	content := strings.TrimSpace(pyGet(payload, "content", ""))
	if author == "" {
		verrs["author_name"] = []string{"This field is required."}
	} else if len([]rune(author)) > 100 {
		verrs["author_name"] = []string{"Ensure this field has no more than 100 characters."}
	}
	rating, valid := toPyInt(payload["rating"])
	if !valid {
		verrs["rating"] = []string{"A valid integer is required."}
	} else if rating < 1 || rating > 5 {
		verrs["rating"] = []string{"Ensure this value is less than or equal to 5."}
	}
	if content == "" {
		verrs["content"] = []string{"This field is required."}
	} else if len([]rune(content)) > 2000 {
		verrs["content"] = []string{"Ensure this field has no more than 2000 characters."}
	}
	if len(verrs) > 0 {
		return Result{Status: 400, Body: verrs}
	}
	now := time.Now().UTC().Format("2006-01-02 15:04:05.999999")
	cm := model.ProductComment{
		ProductID: productID, AuthorName: author, Rating: rating, Content: content,
		IsPublic: true, Created: now, Updated: now,
	}
	if err := s.db.Create(&cm).Error; err != nil {
		return serverError(err)
	}
	return Result{Status: 201, Body: commentDict(commentRow{
		ID: cm.ID, ProductID: productID, AuthorName: author, Rating: rating, Content: content, Created: now,
	})}
}

func ParseID(raw string) (int64, error) {
	return strconv.ParseInt(raw, 10, 64)
}

func ParsePageQuery(c *gin.Context) ListQuery {
	values := map[string]string{}
	for k, vs := range c.Request.URL.Query() {
		if len(vs) > 0 {
			values[k] = vs[0]
		}
	}
	return ListQuery{Path: c.Request.URL.Path, RawQuery: c.Request.URL.RawQuery, values: values}
}

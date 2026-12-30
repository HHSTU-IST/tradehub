package service

import (
	"bytes"
	"compress/gzip"
	"crypto/rand"
	"encoding/base64"
	"fmt"
	"io"
	"os"
	"strings"
	"sync"
	"time"

	"github.com/HHSTU-IST/tradehub/server/internal/auth"
	"github.com/HHSTU-IST/tradehub/server/internal/session"
	"github.com/gin-gonic/gin"
	"github.com/google/uuid"
	"gorm.io/gorm"
)

type Users struct {
	db        *gorm.DB
	jwt       *auth.Manager
	sess      *session.Manager
	scan      *scanStore
	commonPws map[string]bool
}

func NewUsers(db *gorm.DB, jwt *auth.Manager, sess *session.Manager, commonPasswordPath string) *Users {
	u := &Users{db: db, jwt: jwt, sess: sess, scan: newScanStore()}
	u.commonPws = loadCommonPasswords(commonPasswordPath)
	return u
}

type userRow struct {
	ID          int64
	Password    string
	LastLogin   *string
	IsSuperuser bool
	Username    string
	LastName    string
	Email       string
	IsStaff     bool
	IsActive    bool
	DateJoined  string
	FirstName   string
}

const userCols = `SELECT id, password, CAST(last_login AS TEXT) AS last_login, is_superuser,
username, last_name, email, is_staff, is_active,
CAST(date_joined AS TEXT) AS date_joined, first_name FROM auth_user WHERE `

func (s *Users) findUser(where string, args ...any) (*userRow, error) {
	var rows []userRow
	err := s.db.Raw(userCols+where, args...).Scan(&rows).Error
	if err != nil {
		return nil, err
	}
	if len(rows) == 0 {
		return nil, nil
	}
	return &rows[0], nil
}

// authenticate checks credentials against the auth_user table: exact
// username match, active, password check.
func (s *Users) authenticate(username, password string) *userRow {
	u, err := s.findUser("username = ?", username)
	if err != nil || u == nil || !u.IsActive || !auth.VerifyPassword(u.Password, password) {
		return nil
	}
	return u
}

func (s *Users) touchLastLogin(id int64) {
	now := time.Now().UTC().Format("2006-01-02 15:04:05.999999")
	s.db.Exec("UPDATE auth_user SET last_login = ? WHERE id = ?", now, id)
}

func serializeUser(u *userRow) gin.H {
	return gin.H{"id": u.ID, "username": u.Username, "email": u.Email,
		"first_name": u.FirstName, "last_name": u.LastName}
}

func serializeAdmin(u *userRow) gin.H {
	m := serializeUser(u)
	m["is_staff"] = u.IsStaff
	m["is_superuser"] = u.IsSuperuser
	return m
}

func (s *Users) buildProfile(u *userRow) (gin.H, error) {
	var orderCount, paidCount int64
	if err := s.db.Raw("SELECT COUNT(*) FROM orders_order WHERE lower(email) = lower(?)", u.Email).Scan(&orderCount).Error; err != nil {
		return nil, err
	}
	if err := s.db.Raw("SELECT COUNT(*) FROM orders_order WHERE lower(email) = lower(?) AND paid = 1", u.Email).Scan(&paidCount).Error; err != nil {
		return nil, err
	}
	var latest *string
	var rows []string
	if err := s.db.Raw("SELECT CAST(created AS TEXT) FROM orders_order WHERE lower(email) = lower(?) ORDER BY created DESC LIMIT 1", u.Email).Scan(&rows).Error; err != nil {
		return nil, err
	}
	if len(rows) > 0 {
		v := rows[0]
		latest = &v
	}
	return gin.H{
		"id": u.ID, "username": u.Username, "email": u.Email,
		"first_name": u.FirstName, "last_name": u.LastName,
		"date_joined": isoTimePtr(u.DateJoined),
		"last_login":  pyISO(u.LastLogin),
		"stats": gin.H{
			"order_count": orderCount, "paid_order_count": paidCount,
			"latest_order_at": pyISO(latest),
		},
	}, nil
}

// isoTimePtr extends isoTime for values that may be empty strings.
func isoTimePtr(raw string) any {
	if raw == "" {
		return nil
	}
	return isoTime(raw)
}

func pyISO(raw *string) any {
	if raw == nil || *raw == "" {
		return nil
	}
	return isoTime(*raw)
}

// ---------------------------------------------------------------- register

func newSalt() string {
	const chars = "abcdefghijklmnopqrstuvwxyz0123456789"
	b := make([]byte, 12)
	rand.Read(b)
	for i := range b {
		b[i] = chars[int(b[i])%len(chars)]
	}
	return string(b)
}

func normalizeForSimilarity(s string) string {
	var sb strings.Builder
	for _, r := range strings.ToLower(s) {
		if r >= 'a' && r <= 'z' || r >= '0' && r <= '9' {
			sb.WriteRune(r)
		}
	}
	return sb.String()
}

// validatePassword runs the four configured validators. Register validates
// without a user instance, so the similarity check is inert.
func (s *Users) validatePassword(pw string) []string {
	var msgs []string
	if len(pw) < 8 {
		msgs = append(msgs, "This password is too short. It must contain at least 8 characters.")
	}
	if s.commonPws != nil && s.commonPws[strings.ToLower(pw)] {
		msgs = append(msgs, "This password is too common.")
	}
	numeric := len(pw) > 0
	for _, r := range pw {
		if r < '0' || r > '9' {
			numeric = false
			break
		}
	}
	if numeric {
		msgs = append(msgs, "This password is entirely numeric.")
	}
	return msgs
}

func (s *Users) Register(payload map[string]any) Result {
	errs := gin.H{}
	username := strings.TrimSpace(toPyStrGet(payload, "username"))
	email := strings.TrimSpace(toPyStrGet(payload, "email"))
	password := toPyStrGetRaw(payload, "password", "")
	firstName := strings.TrimSpace(toPyStrGet(payload, "first_name"))
	lastName := strings.TrimSpace(toPyStrGet(payload, "last_name"))

	if username == "" {
		errs["username"] = []string{"This field is required."}
	} else if u, _ := s.findUser("lower(username) = lower(?)", username); u != nil {
		errs["username"] = []string{"Username is already taken."}
	}
	if email == "" {
		errs["email"] = []string{"This field is required."}
	} else if u, _ := s.findUser("lower(email) = lower(?)", email); u != nil {
		errs["email"] = []string{"Email is already registered."}
	}
	if password == "" {
		errs["password"] = []string{"This field is required."}
	} else if msgs := s.validatePassword(password); len(msgs) > 0 {
		errs["password"] = msgs
	}
	if len(errs) > 0 {
		return Result{Status: 400, Body: errs}
	}

	now := time.Now().UTC().Format("2006-01-02 15:04:05.999999")
	row := gormUser{
		Password: auth.HashPassword(password, newSalt()), Username: username,
		FirstName: firstName, LastName: lastName, Email: email,
		IsActive: 1, DateJoined: now,
	}
	if err := s.db.Create(&row).Error; err != nil {
		return serverError(err)
	}
	return Result{Status: 201, Body: gin.H{
		"message": "User registered successfully.",
		"user":    serializeUser(&userRow{ID: row.ID, Username: username, Email: email, FirstName: firstName, LastName: lastName}),
	}}
}

// gormUser / gormAddr exist so Create backfills the primary key while time
// columns keep the storage text format.
type gormUser struct {
	ID          int64   `gorm:"column:id;primaryKey;autoIncrement"`
	Password    string  `gorm:"column:password"`
	LastLogin   *string `gorm:"column:last_login"`
	IsSuperuser int     `gorm:"column:is_superuser;default:0"`
	Username    string  `gorm:"column:username"`
	FirstName   string  `gorm:"column:first_name"`
	LastName    string  `gorm:"column:last_name"`
	Email       string  `gorm:"column:email"`
	IsStaff     int     `gorm:"column:is_staff;default:0"`
	IsActive    int     `gorm:"column:is_active"`
	DateJoined  string  `gorm:"column:date_joined"`
}

func (gormUser) TableName() string { return "auth_user" }

type gormAddr struct {
	ID            int64  `gorm:"column:id;primaryKey;autoIncrement"`
	UserID        int64  `gorm:"column:user_id"`
	RecipientName string `gorm:"column:recipient_name"`
	Phone         string `gorm:"column:phone"`
	Province      string `gorm:"column:province"`
	City          string `gorm:"column:city"`
	District      string `gorm:"column:district"`
	AddressLine   string `gorm:"column:address_line"`
	PostalCode    string `gorm:"column:postal_code"`
	IsDefault     int    `gorm:"column:is_default"`
	CreatedAt     string `gorm:"column:created_at"`
	UpdatedAt     string `gorm:"column:updated_at"`
}

func (gormAddr) TableName() string { return "users_shippingaddress" }

// ------------------------------------------------------------------ login

func (s *Users) Login(payload map[string]any) Result {
	username := strings.TrimSpace(toPyStrGet(payload, "username"))
	password := toPyStrGetRaw(payload, "password", "")
	u := s.authenticate(username, password)
	if u == nil {
		return Result{Status: 400, Body: gin.H{"detail": "Invalid username or password."}}
	}
	return s.issueTokens(u, "Login successful.")
}

func (s *Users) AdminLogin(c *gin.Context, payload map[string]any) Result {
	username := strings.TrimSpace(toPyStrGet(payload, "username"))
	password := toPyStrGetRaw(payload, "password", "")
	u := s.authenticate(username, password)
	if u == nil {
		return Result{Status: 400, Body: gin.H{"detail": "Invalid username or password."}}
	}
	if !u.IsStaff {
		return Result{Status: 403, Body: gin.H{"detail": "Admin access required."}}
	}
	res := s.issueTokens(u, "Admin login successful.")
	res.Body.(gin.H)["admin"] = serializeAdmin(u)
	delete(res.Body.(gin.H), "user")
	s.loginSession(c, u)
	return res
}

// loginSession binds the request session to the user before the JSON body is
// written; the sessionid cookie is re-issued by Finalize.
func (s *Users) loginSession(c *gin.Context, u *userRow) {
	st := s.sess.Load(c)
	st.Login(u.ID)
	s.sess.Finalize(c, st, 200)
}

func (s *Users) issueTokens(u *userRow, message string) Result {
	s.touchLastLogin(u.ID)
	access, accessExp, err := s.jwt.IssueAccess(u.ID, u.Username, u.IsStaff)
	if err != nil {
		return serverError(err)
	}
	refresh, refreshExp, err := s.jwt.IssueRefresh(u.ID, u.Username, u.IsStaff)
	if err != nil {
		return serverError(err)
	}
	return Result{Status: 200, Body: gin.H{
		"message": message, "user": serializeUser(u),
		"access": access, "expires_in": remainingSeconds(accessExp),
	}, Access: access, Refresh: refresh, RefreshExp: refreshExp}
}

func (s *Users) Refresh(rawToken string) Result {
	claims, err := s.jwt.Parse(rawToken, "refresh")
	if err != nil {
		return Result{Status: 401, Body: gin.H{"detail": "Invalid or expired refresh token."}}
	}
	access, exp, err := s.jwt.IssueAccess(claims.UID, claims.Username, claims.Staff)
	if err != nil {
		return serverError(err)
	}
	return Result{Status: 200, Body: gin.H{
		"access": access, "expires_in": int(time.Until(exp).Seconds()), "token_type": "Bearer",
	}}
}

func (s *Users) Logout(c *gin.Context) Result {
	uname := ""
	if v, ok := c.Get(auth.CtxUsername); ok {
		uname = v.(string)
	}
	st := s.sess.Load(c)
	if uid, ok := st.AuthUserID(); ok && uname == "" {
		if u, err := s.findUser("id = ?", uid); err == nil && u != nil {
			uname = u.Username
		}
	}
	// The session is flushed regardless of auth state.
	st.Logout()
	s.sess.Finalize(c, st, 200)
	if uname == "" {
		return Result{Status: 200, Body: gin.H{"message": "No active login session."}}
	}
	revoked := false
	if raw := refreshTokenFrom(c); raw != "" {
		if claims, err := s.jwt.Parse(raw, "refresh"); err == nil {
			s.jwt.Revoke(claims.JTI, claims.ExpiresAt.Time)
			revoked = true
		}
	}
	return Result{Status: 200, Body: gin.H{
		"message": "Logout successful.", "username": uname,
	}, Revoked: revoked}
}

func (s *Users) AdminLogout(c *gin.Context) Result {
	st := s.sess.Load(c)
	st.Logout()
	s.sess.Finalize(c, st, 200)
	return Result{Status: 200, Body: gin.H{"message": "Admin logout successful."}}
}

func refreshTokenFrom(c *gin.Context) string {
	if ck, err := c.Request.Cookie(auth.RefreshCookie); err == nil && ck.Value != "" {
		return ck.Value
	}
	return ""
}

// ---------------------------------------------------------------- profile

// resolveActor returns the effective user for endpoints that accept either a
// Bearer token (new) or username+current_password (legacy contract).
// The per-endpoint error shapes differ; the flags reproduce them:
//   - requireUsername/requirePassword: 400 field-required pre-checks
//   - passwordMissing401: profile_detail / addresses return 401 detail instead
func (s *Users) resolveActor(c *gin.Context, payload map[string]any, requireUsername, requirePassword, passwordMissing401 bool) (*userRow, *Result) {
	username := strings.TrimSpace(toPyStrGet(payload, "username"))
	uidAny, authed := c.Get(auth.CtxUID)
	staffAny, _ := c.Get(auth.CtxStaff)
	staff, _ := staffAny.(bool)

	if authed {
		uid := uidAny.(int64)
		if username == "" {
			u, err := s.findUser("id = ?", uid)
			if err != nil {
				r := serverError(err)
				return nil, &r
			}
			if u != nil {
				return u, nil
			}
		} else {
			u, err := s.findUser("lower(username) = lower(?)", username)
			if err != nil {
				r := serverError(err)
				return nil, &r
			}
			if u != nil && (u.ID == uid || staff) {
				return u, nil
			}
		}
	}
	if requireUsername && username == "" {
		r := Result{Status: 400, Body: gin.H{"username": []string{"This field is required."}}}
		return nil, &r
	}
	currentPassword := toPyStrGetRaw(payload, "current_password", "")
	if currentPassword == "" && requirePassword {
		if passwordMissing401 {
			r := Result{Status: 401, Body: gin.H{"detail": "Authentication required."}}
			return nil, &r
		}
		r := Result{Status: 400, Body: gin.H{"current_password": []string{"This field is required."}}}
		return nil, &r
	}
	u := s.authenticate(username, currentPassword)
	if u == nil {
		r := Result{Status: 400, Body: gin.H{"current_password": []string{"Current password is incorrect."}}}
		return nil, &r
	}
	return u, nil
}

func (s *Users) Profile(c *gin.Context, payload map[string]any) Result {
	username := strings.TrimSpace(toPyStrGet(payload, "username"))
	if username == "" {
		return Result{Status: 400, Body: gin.H{"username": []string{"This field is required."}}}
	}
	target, err := s.findUser("lower(username) = lower(?)", username)
	if err != nil {
		return serverError(err)
	}
	if target == nil {
		return Result{Status: 404, Body: gin.H{"detail": "User not found."}}
	}
	uidAny, authed := c.Get(auth.CtxUID)
	staffAny, _ := c.Get(auth.CtxStaff)
	staff, _ := staffAny.(bool)
	if authed && (uidAny.(int64) == target.ID || staff) {
		p, err := s.buildProfile(target)
		if err != nil {
			return serverError(err)
		}
		return Result{Status: 200, Body: gin.H{"user": p}}
	}
	currentPassword := toPyStrGetRaw(payload, "current_password", "")
	if currentPassword == "" {
		return Result{Status: 401, Body: gin.H{"detail": "Authentication required."}}
	}
	if s.authenticate(username, currentPassword) == nil {
		return Result{Status: 400, Body: gin.H{"current_password": []string{"Current password is incorrect."}}}
	}
	p, err := s.buildProfile(target)
	if err != nil {
		return serverError(err)
	}
	return Result{Status: 200, Body: gin.H{"user": p}}
}

func (s *Users) ProfileUpdate(c *gin.Context, payload map[string]any) Result {
	u, fail := s.resolveActor(c, payload, true, true, false)
	if fail != nil {
		return *fail
	}
	if emailVal, present := payload["email"]; present {
		next := strings.TrimSpace(toPyStr(emailVal))
		if next == "" {
			return Result{Status: 400, Body: gin.H{"email": []string{"This field is required."}}}
		}
		other, err := s.findUser("lower(email) = lower(?) AND id <> ?", next, u.ID)
		if err != nil {
			return serverError(err)
		}
		if other != nil {
			return Result{Status: 400, Body: gin.H{"email": []string{"Email is already registered by another account."}}}
		}
		u.Email = next
	}
	if _, ok := payload["first_name"]; ok {
		u.FirstName = orEmptyStr(payload["first_name"])
	}
	if _, ok := payload["last_name"]; ok {
		u.LastName = orEmptyStr(payload["last_name"])
	}
	res := s.db.Exec("UPDATE auth_user SET email = ?, first_name = ?, last_name = ? WHERE id = ?",
		u.Email, u.FirstName, u.LastName, u.ID)
	if res.Error != nil {
		return serverError(res.Error)
	}
	p, err := s.buildProfile(u)
	if err != nil {
		return serverError(err)
	}
	return Result{Status: 200, Body: gin.H{
		"message": "Profile updated successfully.", "user": p,
	}}
}

func orEmptyStr(v any) string {
	if v == nil {
		return ""
	}
	return toPyStr(v)
}

// toPyStrGet: str(payload.get(k, "")) — missing key means "".
func toPyStrGet(payload map[string]any, k string) string {
	if v, ok := payload[k]; ok {
		return toPyStr(v)
	}
	return ""
}

func toPyStrGetRaw(payload map[string]any, k, missing string) string {
	if v, ok := payload[k]; ok {
		return toPyStr(v)
	}
	return missing
}

// ------------------------------------------------------------ addresses

type addrRow struct {
	ID            int64
	UserID        int64
	RecipientName string
	Phone         string
	Province      string
	City          string
	District      string
	AddressLine   string
	PostalCode    string
	IsDefault     bool
	CreatedAt     string
	UpdatedAt     string
}

const addrCols = `SELECT id, user_id, recipient_name, phone, province, city, district,
address_line, postal_code, is_default,
CAST(created_at AS TEXT) AS created_at, CAST(updated_at AS TEXT) AS updated_at
FROM users_shippingaddress WHERE `

func serializeAddr(a *addrRow) gin.H {
	var segs []string
	for _, s := range []string{a.Province, a.City, a.District, a.AddressLine} {
		if s != "" {
			segs = append(segs, s)
		}
	}
	return gin.H{
		"id": a.ID, "recipient_name": a.RecipientName, "phone": a.Phone,
		"province": a.Province, "city": a.City, "district": a.District,
		"address_line": a.AddressLine, "postal_code": a.PostalCode,
		"is_default": a.IsDefault, "full_address": strings.Join(segs, " "),
		"created_at": isoTime(a.CreatedAt), "updated_at": isoTime(a.UpdatedAt),
	}
}

func (s *Users) listAddresses(uid int64) ([]addrRow, error) {
	var rows []addrRow
	err := s.db.Raw(addrCols+"user_id = ? ORDER BY is_default DESC, updated_at DESC, id DESC", uid).Scan(&rows).Error
	return rows, err
}

func (s *Users) findAddress(uid, id int64) (*addrRow, error) {
	rows, err := s.listAllAddresses(id, uid)
	if err != nil || len(rows) == 0 {
		return nil, err
	}
	return &rows[0], nil
}

func (s *Users) listAllAddresses(id, uid int64) ([]addrRow, error) {
	var rows []addrRow
	err := s.db.Raw(addrCols+"id = ? AND user_id = ?", id, uid).Scan(&rows).Error
	return rows, err
}

func (s *Users) setDefault(uid int64, a *addrRow) error {
	if err := s.db.Exec("UPDATE users_shippingaddress SET is_default = 0 WHERE user_id = ? AND id <> ?", uid, a.ID).Error; err != nil {
		return err
	}
	if !a.IsDefault {
		a.IsDefault = true
		return s.db.Exec("UPDATE users_shippingaddress SET is_default = 1 WHERE id = ?", a.ID).Error
	}
	return nil
}

func (s *Users) ensureDefault(uid int64) error {
	var n int64
	if err := s.db.Raw("SELECT COUNT(*) FROM users_shippingaddress WHERE user_id = ? AND is_default = 1", uid).Scan(&n).Error; err != nil {
		return err
	}
	if n > 0 {
		return nil
	}
	rows, err := s.listAddresses(uid)
	if err != nil || len(rows) == 0 {
		return err
	}
	return s.db.Exec("UPDATE users_shippingaddress SET is_default = 1 WHERE id = ?", rows[0].ID).Error
}

func (s *Users) AddressList(c *gin.Context, payload map[string]any) Result {
	u, fail := s.resolveActor(c, payload, true, true, false)
	if fail != nil {
		return *fail
	}
	rows, err := s.listAddresses(u.ID)
	if err != nil {
		return serverError(err)
	}
	out := make([]gin.H, 0, len(rows))
	for i := range rows {
		out = append(out, serializeAddr(&rows[i]))
	}
	return Result{Status: 200, Body: gin.H{"addresses": out}}
}

func (s *Users) AddressCreate(c *gin.Context, payload map[string]any) Result {
	u, fail := s.resolveActor(c, payload, false, false, false)
	if fail != nil {
		return *fail
	}
	errs := gin.H{}
	for _, f := range []string{"recipient_name", "phone", "province", "city", "address_line"} {
		if strings.TrimSpace(toPyStrGet(payload, f)) == "" {
			errs[f] = []string{"This field is required."}
		}
	}
	if len(errs) > 0 {
		return Result{Status: 400, Body: errs}
	}
	var has int64
	s.db.Raw("SELECT COUNT(*) FROM users_shippingaddress WHERE user_id = ?", u.ID).Scan(&has)
	reqDefault := truthy(payload["is_default"])
	isDefault := reqDefault || has == 0
	now := time.Now().UTC().Format("2006-01-02 15:04:05.999999")
	a := &addrRow{
		UserID:        u.ID,
		RecipientName: strings.TrimSpace(toPyStrGetRaw(payload, "recipient_name", "")),
		Phone:         strings.TrimSpace(toPyStrGetRaw(payload, "phone", "")),
		Province:      strings.TrimSpace(toPyStrGetRaw(payload, "province", "")),
		City:          strings.TrimSpace(toPyStrGetRaw(payload, "city", "")),
		District:      strings.TrimSpace(toPyStrGetRaw(payload, "district", "")),
		AddressLine:   strings.TrimSpace(toPyStrGetRaw(payload, "address_line", "")),
		PostalCode:    strings.TrimSpace(toPyStrGetRaw(payload, "postal_code", "")),
		IsDefault:     isDefault,
		CreatedAt:     now, UpdatedAt: now,
	}
	row := gormAddr{
		UserID: u.ID, RecipientName: a.RecipientName, Phone: a.Phone,
		Province: a.Province, City: a.City, District: a.District,
		AddressLine: a.AddressLine, PostalCode: a.PostalCode,
		IsDefault: b2i(isDefault), CreatedAt: now, UpdatedAt: now,
	}
	if err := s.db.Create(&row).Error; err != nil {
		return serverError(err)
	}
	a.ID = row.ID
	a.IsDefault = isDefault
	if isDefault {
		if err := s.setDefault(u.ID, a); err != nil {
			return serverError(err)
		}
	}
	return Result{Status: 201, Body: gin.H{
		"message": "Shipping address created successfully.", "address": serializeAddr(a),
	}}
}

func truthy(v any) bool {
	switch t := v.(type) {
	case bool:
		return t
	case float64:
		return t != 0
	case string:
		return t != ""
	case nil:
		return false
	default:
		return true
	}
}

func b2i(b bool) int {
	if b {
		return 1
	}
	return 0
}

// addr404 returns the object-not-found shape for a missing ShippingAddress.
func addr404() Result {
	return Result{Status: 404, Body: gin.H{"detail": "Not Found: No ShippingAddress matches the given query."}}
}

func (s *Users) AddressUpdate(c *gin.Context, id int64, payload map[string]any) Result {
	u, fail := s.resolveActor(c, payload, false, false, false)
	if fail != nil {
		return *fail
	}
	a, err := s.findAddress(u.ID, id)
	if err != nil {
		return serverError(err)
	}
	if a == nil {
		return addr404()
	}
	editable := []string{"recipient_name", "phone", "province", "city", "district", "address_line", "postal_code", "is_default"}
	present := false
	for _, f := range editable {
		if _, ok := payload[f]; ok {
			present = true
			break
		}
	}
	if !present {
		return Result{Status: 400, Body: gin.H{"detail": "At least one address field must be provided."}}
	}
	nextDefault, hasND := payload["is_default"]
	if hasND && nextDefault == false && a.IsDefault {
		return Result{Status: 400, Body: gin.H{"detail": "Default address cannot be unset directly. Set another address as default instead."}}
	}
	sets := []string{}
	args := []any{}
	for _, f := range editable {
		if f == "is_default" {
			continue
		}
		raw, ok := payload[f]
		if !ok {
			continue
		}
		v := orEmptyStr(raw)
		switch f {
		case "recipient_name", "phone", "province", "city", "address_line":
			v = strings.TrimSpace(v)
		}
		cur := map[string]*string{
			"recipient_name": &a.RecipientName, "phone": &a.Phone, "province": &a.Province,
			"city": &a.City, "district": &a.District, "address_line": &a.AddressLine,
			"postal_code": &a.PostalCode,
		}[f]
		if *cur != v {
			*cur = v
			sets = append(sets, f+" = ?")
			args = append(args, v)
		}
	}
	setDefaultFlag := truthy(nextDefault) && !a.IsDefault
	if setDefaultFlag {
		a.IsDefault = true
		sets = append(sets, "is_default = ?")
		args = append(args, 1)
	}
	// updated_at behaves like auto_now: bump only when there are field changes.
	if len(sets) > 0 {
		sets = append(sets, "updated_at = ?")
		args = append(args, time.Now().UTC().Format("2006-01-02 15:04:05.999999"))
		args = append(args, a.ID)
		if err := s.db.Exec("UPDATE users_shippingaddress SET "+strings.Join(sets, ", ")+" WHERE id = ?", args...).Error; err != nil {
			return serverError(err)
		}
		var fresh []addrRow
		fresh, err = s.listAllAddresses(a.ID, u.ID)
		if err == nil && len(fresh) > 0 {
			a = &fresh[0]
		}
	}
	if truthy(nextDefault) {
		if err := s.setDefault(u.ID, a); err != nil {
			return serverError(err)
		}
	} else {
		if err := s.ensureDefault(u.ID); err != nil {
			return serverError(err)
		}
	}
	return Result{Status: 200, Body: gin.H{
		"message": "Shipping address updated successfully.", "address": serializeAddr(a),
	}}
}

func (s *Users) AddressDelete(c *gin.Context, id int64, payload map[string]any) Result {
	u, fail := s.resolveActor(c, payload, false, false, false)
	if fail != nil {
		return *fail
	}
	a, err := s.findAddress(u.ID, id)
	if err != nil {
		return serverError(err)
	}
	if a == nil {
		return addr404()
	}
	if err := s.db.Exec("DELETE FROM users_shippingaddress WHERE id = ?", a.ID).Error; err != nil {
		return serverError(err)
	}
	if a.IsDefault {
		if err := s.ensureDefault(u.ID); err != nil {
			return serverError(err)
		}
	}
	return Result{Status: 200, Body: gin.H{"message": "Shipping address deleted successfully."}}
}

func (s *Users) AddressSetDefault(c *gin.Context, id int64, payload map[string]any) Result {
	u, fail := s.resolveActor(c, payload, false, false, false)
	if fail != nil {
		return *fail
	}
	a, err := s.findAddress(u.ID, id)
	if err != nil {
		return serverError(err)
	}
	if a == nil {
		return addr404()
	}
	if err := s.setDefault(u.ID, a); err != nil {
		return serverError(err)
	}
	return Result{Status: 200, Body: gin.H{
		"message": "Default address updated successfully.", "address": serializeAddr(a),
	}}
}

func (s *Users) AdminStatus(c *gin.Context) Result {
	var uid int64
	if uidAny, authed := c.Get(auth.CtxUID); authed {
		if staffAny, ok := c.Get(auth.CtxStaff); ok && staffAny.(bool) {
			uid = uidAny.(int64)
		}
	}
	if uid == 0 {
		st := s.sess.Load(c)
		if id, ok := st.AuthUserID(); ok {
			uid = id
		}
	}
	if uid == 0 {
		return Result{Status: 200, Body: gin.H{"authenticated": false}}
	}
	u, err := s.findUser("id = ?", uid)
	if err != nil {
		return serverError(err)
	}
	if u == nil || !u.IsStaff {
		return Result{Status: 200, Body: gin.H{"authenticated": false}}
	}
	return Result{Status: 200, Body: gin.H{"authenticated": true, "admin": serializeAdmin(u)}}
}

// ------------------------------------------------------------ scan login

type scanSession struct {
	Provider    string
	Status      string
	ExpiresAt   time.Time
	ConfirmedAt *time.Time
	ConsumedAt  *time.Time
	UserID      *int64
	Username    *string
	Ticket      *string
	PollToken   string
}

type scanStore struct {
	mu   sync.Mutex
	data map[string]*scanSession
}

func newScanStore() *scanStore { return &scanStore{data: map[string]*scanSession{}} }

const scanTTL = 180 * time.Second

// scanGrace keeps an expired session readable as "expired" to pollers for a
// while; create() prunes entries older than this so the store cannot grow
// without bound (the create endpoint is anonymous).
const scanGrace = 10 * time.Minute

// maxScanSessions is the hard cap on concurrently tracked scan flows.
const maxScanSessions = 10000

func (st *scanStore) create(id string, s *scanSession) bool {
	st.mu.Lock()
	defer st.mu.Unlock()
	cutoff := time.Now().UTC().Add(-scanGrace)
	for k, e := range st.data {
		if e.ExpiresAt.Before(cutoff) {
			delete(st.data, k)
		}
	}
	if len(st.data) >= maxScanSessions {
		return false
	}
	st.data[id] = s
	return true
}

func tokenURLSafe(n int) string {
	b := make([]byte, n)
	rand.Read(b)
	return base64.RawURLEncoding.EncodeToString(b)
}

func (st *scanStore) load(id string) *scanSession {
	st.mu.Lock()
	defer st.mu.Unlock()
	s := st.data[id]
	if s == nil {
		return nil
	}
	if time.Now().UTC().After(s.ExpiresAt) && (s.Status == "pending" || s.Status == "confirmed") {
		s.Status = "expired"
		s.Ticket = nil
	}
	return s
}

func (u *Users) ScanCreateSession(payload map[string]any) Result {
	provider, perr := normalizeProvider(payload["provider"])
	if perr != nil {
		return Result{Status: 400, Body: perr}
	}
	id := uuid.NewString()
	exp := time.Now().UTC().Add(scanTTL)
	poll := tokenURLSafe(24)
	s := &scanSession{Provider: provider, Status: "pending", ExpiresAt: exp, PollToken: poll}
	if !u.scan.create(id, s) {
		return Result{Status: 429, Body: gin.H{
			"detail": "Too many active scan-login sessions. Try again later."}}
	}
	return Result{Status: 201, Body: gin.H{
		"session_id": id, "provider": provider, "status": "pending",
		"expires_at": pyTimeISO(exp), "expires_in": remainingSeconds(exp), "poll_token": poll,
	}}
}

func normalizeProvider(v any) (string, gin.H) {
	provider := strings.ToLower(strings.TrimSpace(orEmptyStr(v)))
	if provider == "" {
		provider = "wechat"
	}
	if provider != "wechat" {
		return "", gin.H{"provider": []string{"Only 'wechat' is supported."}}
	}
	return provider, nil
}

func pyTimeISO(t time.Time) string {
	return isoTime(t.Format("2006-01-02 15:04:05.999999"))
}

func pyTimeISOptr(t *time.Time) any {
	if t == nil {
		return nil
	}
	return pyTimeISO(*t)
}

func remainingSeconds(t time.Time) int {
	d := int(time.Until(t).Seconds())
	if d < 0 {
		return 0
	}
	return d
}

func (u *Users) ScanStatus(id string, pollToken string) Result {
	s := u.scan.load(id)
	if s == nil {
		return Result{Status: 404, Body: gin.H{"detail": "Scan login session not found."}}
	}
	var ticket any
	if s.Ticket != nil && s.Status == "confirmed" && pollToken != "" && s.PollToken != "" &&
		constTimeEqual(pollToken, s.PollToken) {
		ticket = *s.Ticket
	}
	return Result{Status: 200, Body: gin.H{
		"session_id": id, "provider": s.Provider, "status": s.Status,
		"expires_at": pyTimeISO(s.ExpiresAt), "expires_in": remainingSeconds(s.ExpiresAt),
		"confirmed_at": pyTimeISOptr(s.ConfirmedAt), "consumed_at": pyTimeISOptr(s.ConsumedAt),
		"username": s.Username, "login_ticket": ticket,
	}}
}

func constTimeEqual(a, b string) bool {
	if len(a) != len(b) {
		return false
	}
	var acc byte
	for i := 0; i < len(a); i++ {
		acc |= a[i] ^ b[i]
	}
	return acc == 0
}

func (u *Users) ScanConfirm(payload map[string]any) Result {
	id := strings.TrimSpace(toPyStrGet(payload, "session_id"))
	provider, perr := normalizeProvider(payload["provider"])
	if perr != nil {
		return Result{Status: 400, Body: perr}
	}
	username := strings.TrimSpace(toPyStrGet(payload, "username"))
	password := toPyStrGetRaw(payload, "password", "")
	s := u.scan.load(id)
	if s == nil {
		return Result{Status: 404, Body: gin.H{"detail": "Scan login session not found."}}
	}
	if s.Provider != provider {
		return Result{Status: 400, Body: gin.H{"detail": "Scan login provider mismatch."}}
	}
	if s.Status != "pending" {
		return Result{Status: 400, Body: gin.H{"detail": fmt.Sprintf("Current session status is '%s'.", s.Status)}}
	}
	usr := u.authenticate(username, password)
	if usr == nil {
		return Result{Status: 400, Body: gin.H{"detail": "Invalid username or password."}}
	}
	now := time.Now().UTC()
	s.Status = "confirmed"
	s.ConfirmedAt = &now
	s.UserID = &usr.ID
	s.Username = &usr.Username
	ticket := tokenURLSafe(24)
	s.Ticket = &ticket
	return Result{Status: 200, Body: gin.H{
		"message":    "WeChat scan confirmed. Return to desktop to complete login.",
		"session_id": id, "provider": s.Provider, "status": s.Status,
	}}
}

func (s *Users) ScanComplete(c *gin.Context, payload map[string]any) Result {
	id := strings.TrimSpace(toPyStrGet(payload, "session_id"))
	provider, perr := normalizeProvider(payload["provider"])
	if perr != nil {
		return Result{Status: 400, Body: perr}
	}
	ticketIn := toPyStrGetRaw(payload, "login_ticket", "")
	ss := s.scan.load(id)
	if ss == nil {
		return Result{Status: 404, Body: gin.H{"detail": "Scan login session not found."}}
	}
	if ss.Provider != provider {
		return Result{Status: 400, Body: gin.H{"detail": "Scan login provider mismatch."}}
	}
	if ss.Status != "confirmed" {
		return Result{Status: 400, Body: gin.H{"detail": fmt.Sprintf("Current session status is '%s'.", ss.Status)}}
	}
	if ss.Ticket == nil || !constTimeEqual(ticketIn, *ss.Ticket) {
		return Result{Status: 400, Body: gin.H{"detail": "Invalid login ticket."}}
	}
	usr, err := s.findUser("id = ?", *ss.UserID)
	if err != nil {
		return serverError(err)
	}
	if usr == nil {
		return Result{Status: 404, Body: gin.H{"detail": "User not found."}}
	}
	now := time.Now().UTC()
	ss.Status = "consumed"
	ss.ConsumedAt = &now
	ss.Ticket = nil
	// The scan login completes by binding the session to the user.
	s.loginSession(c, usr)
	return Result{Status: 200, Body: gin.H{
		"message": "WeChat scan login successful.", "session_id": id,
		"provider": ss.Provider, "status": ss.Status, "user": serializeUser(usr),
	}}
}

func s2find(u *Users, id int64) (*userRow, error) { return u.findUser("id = ?", id) }

func loadCommonPasswords(path string) map[string]bool {
	set := map[string]bool{}
	data, err := os.ReadFile(path)
	if err != nil {
		return nil
	}
	if strings.HasSuffix(path, ".gz") {
		zr, err := gzip.NewReader(bytes.NewReader(data))
		if err != nil {
			return nil
		}
		defer zr.Close()
		data, err = io.ReadAll(zr)
		if err != nil {
			return nil
		}
	}
	for _, line := range strings.Split(string(data), "\n") {
		if line = strings.TrimSpace(line); line != "" {
			set[line] = true
		}
	}
	return set
}

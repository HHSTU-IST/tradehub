package session

import (
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"github.com/gin-gonic/gin"
	"github.com/glebarez/sqlite"
	"gorm.io/gorm"
	"gorm.io/gorm/logger"
)

func newTestManager(t *testing.T) *Manager {
	t.Helper()
	// Shared-cache URI so every pooled connection sees the same schema and rows.
	db, err := gorm.Open(sqlite.Open("file::memory:?cache=shared"), &gorm.Config{
		Logger: logger.Default.LogMode(logger.Silent),
	})
	if err != nil {
		t.Fatalf("open test db: %v", err)
	}
	return NewManager(db, true)
}

// ctxWith returns a gin context whose request carries the given session
// cookie (empty cookie means no sessionid header at all).
func ctxWith(key string) (*gin.Context, *httptest.ResponseRecorder) {
	resp := httptest.NewRecorder()
	c, _ := gin.CreateTestContext(resp)
	req := httptest.NewRequest("GET", "/x", nil)
	if key != "" {
		req.AddCookie(&http.Cookie{Name: "sessionid", Value: key})
	}
	c.Request = req
	return c, resp
}

func cookieFrom(t *testing.T, resp *httptest.ResponseRecorder) *http.Cookie {
	t.Helper()
	for _, ck := range resp.Result().Cookies() {
		if ck.Name == "sessionid" {
			return ck
		}
	}
	return nil
}

func TestLoadEmptyWithoutCookie(t *testing.T) {
	m := newTestManager(t)
	c, _ := ctxWith("")
	st := m.Load(c)
	if _, ok := st.AuthUserID(); ok {
		t.Fatal("fresh request must not be authenticated")
	}
}

func TestLoginPersistsThenReadsBack(t *testing.T) {
	m := newTestManager(t)
	c, resp := ctxWith("")
	st := m.Load(c)
	st.Login(42)
	m.Finalize(c, st, 200)

	ck := cookieFrom(t, resp)
	if ck == nil || len(ck.Value) != 32 {
		t.Fatalf("expected a 32-char session cookie, got %+v", ck)
	}
	if !ck.Secure {
		t.Error("Secure flag must follow the manager config")
	}

	c2, _ := ctxWith(ck.Value)
	st2 := m.Load(c2)
	uid, ok := st2.AuthUserID()
	if !ok || uid != 42 {
		t.Fatalf("reload by cookie: got uid=%d ok=%v", uid, ok)
	}
}

func TestLoginSameUserKeepsKey(t *testing.T) {
	m := newTestManager(t)
	c, resp := ctxWith("")
	st := m.Load(c)
	st.Login(7)
	m.Finalize(c, st, 200)
	key := cookieFrom(t, resp).Value

	c2, _ := ctxWith(key)
	st2 := m.Load(c2)
	st2.Login(7)
	if st2.Key != key {
		t.Fatalf("re-auth as same user must keep the key: %q -> %q", key, st2.Key)
	}
}

func TestLoginDifferentUserRotatesKey(t *testing.T) {
	m := newTestManager(t)
	c, resp := ctxWith("")
	st := m.Load(c)
	st.Login(7)
	m.Finalize(c, st, 200)
	oldKey := cookieFrom(t, resp).Value

	c2, resp2 := ctxWith(oldKey)
	st2 := m.Load(c2)
	st2.Set("cart", "keepme")
	st2.Login(8)
	if st2.Key != "" {
		t.Fatalf("switching users must cycle to a fresh key (Key=%q)", st2.Key)
	}
	m.Finalize(c2, st2, 200)
	newKey := cookieFrom(t, resp2).Value
	if newKey == oldKey {
		t.Fatal("new session cookie must differ from the old one")
	}

	// Old row is gone: loading it yields an unauthenticated store.
	c3, _ := ctxWith(oldKey)
	if _, ok := m.Load(c3).AuthUserID(); ok {
		t.Fatal("old session key must no longer resolve to a user")
	}
	// Switching users flushes the session: the new user must not inherit
	// the previous user's cart.
	c4, _ := ctxWith(newKey)
	st4 := m.Load(c4)
	if uid, ok := st4.AuthUserID(); !ok || uid != 8 {
		t.Fatalf("new session user: uid=%d ok=%v", uid, ok)
	}
	if v, _ := st4.Data.Get("cart"); v != nil {
		t.Fatalf("cart must be flushed on user switch, got %v", v)
	}
}

func TestLoginAnonymousKeepsCartRotatesKey(t *testing.T) {
	m := newTestManager(t)
	// Guest session holds a cart but no user.
	c, resp := ctxWith("")
	st := m.Load(c)
	st.Set("cart", "item-3")
	m.Finalize(c, st, 200)
	guestKey := cookieFrom(t, resp).Value

	// Logging in as a user cycles the key but preserves the cart.
	c2, resp2 := ctxWith(guestKey)
	st2 := m.Load(c2)
	st2.Login(5)
	if st2.Key != "" {
		t.Fatalf("anonymous session must cycle to a fresh key (Key=%q)", st2.Key)
	}
	m.Finalize(c2, st2, 200)
	userKey := cookieFrom(t, resp2).Value
	if userKey == guestKey {
		t.Fatal("session id must rotate when binding a user")
	}

	c3, _ := ctxWith(guestKey)
	if v, _ := m.Load(c3).Data.Get("cart"); v != nil {
		t.Fatal("old guest row must be dropped after key rotation")
	}
	c4, _ := ctxWith(userKey)
	st4 := m.Load(c4)
	if uid, ok := st4.AuthUserID(); !ok || uid != 5 {
		t.Fatalf("expected user 5, got uid=%d ok=%v", uid, ok)
	}
	if v, _ := st4.Data.Get("cart"); v != "item-3" {
		t.Fatalf("cart must survive anonymous->user login, got %v", v)
	}
}

func TestLogoutDropsRowAndClearsCookie(t *testing.T) {
	m := newTestManager(t)
	c, resp := ctxWith("")
	st := m.Load(c)
	st.Login(9)
	m.Finalize(c, st, 200)
	key := cookieFrom(t, resp).Value

	c2, resp2 := ctxWith(key)
	st2 := m.Load(c2)
	st2.Logout()
	m.Finalize(c2, st2, 200)

	ck := cookieFrom(t, resp2)
	if ck == nil || ck.Value != "" {
		t.Fatalf("logout must clear the cookie, got %+v", ck)
	}
	c3, _ := ctxWith(key)
	if _, ok := m.Load(c3).AuthUserID(); ok {
		t.Fatal("session row must be deleted on logout")
	}
}

func TestExpiredRowIgnoredAndDropped(t *testing.T) {
	m := newTestManager(t)
	m.db.Exec("INSERT INTO "+tableName+" (session_key, session_data, expires_at) VALUES (?, ?, ?)",
		"stalekey", `{"user_id":"3"}`, time.Now().UTC().Add(-time.Hour).Format(time.RFC3339))

	c, _ := ctxWith("stalekey")
	st := m.Load(c)
	if _, ok := st.AuthUserID(); ok {
		t.Fatal("expired session must not authenticate")
	}
	if st.Key != "" {
		t.Fatal("expired session must reset the key so it is not written back")
	}
	var n int64
	m.db.Raw("SELECT COUNT(*) FROM "+tableName+" WHERE session_key = ?", "stalekey").Scan(&n)
	if n != 0 {
		t.Fatal("expired row must be deleted on load")
	}
}

func TestCartOnlySessionHasNoUser(t *testing.T) {
	m := newTestManager(t)
	c, resp := ctxWith("")
	st := m.Load(c)
	st.Set("cart_items", "3")
	m.Finalize(c, st, 200)

	key := cookieFrom(t, resp).Value
	c2, _ := ctxWith(key)
	st2 := m.Load(c2)
	if _, ok := st2.AuthUserID(); ok {
		t.Fatal("a cart session without user_id must stay anonymous")
	}
	if v, _ := st2.Data.Get("cart_items"); v != "3" {
		t.Fatalf("cart value lost: %v", v)
	}
}

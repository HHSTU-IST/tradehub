// Package session provides database-backed application sessions: an opaque
// HttpOnly cookie names a server-side row holding a JSON object. Values
// round-trip through Object, an order-preserving JSON object, because the
// cart and its API responses iterate keys in insertion order.
package session

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"net/http"
	"time"

	"github.com/gin-gonic/gin"
	"gorm.io/gorm"
)

const (
	cookieName = "sessionid"
	cookiePath = "/"
	tableName  = "app_session"
	defaultAge = 14 * 24 * time.Hour
)

type Manager struct {
	db     *gorm.DB
	age    time.Duration
	secure bool
}

func NewManager(db *gorm.DB, secure bool) *Manager {
	db.Exec(`CREATE TABLE IF NOT EXISTS ` + tableName + ` (
		session_key  TEXT PRIMARY KEY,
		session_data TEXT NOT NULL,
		expires_at   TEXT NOT NULL
	)`)
	m := &Manager{db: db, age: defaultAge, secure: secure}
	go m.janitor()
	return m
}

// janitor deletes session rows nobody loads anymore (abandoned cookies).
// Load only sweeps rows it happens to hit. RFC3339 UTC strings compare
// lexicographically in chronological order.
func (m *Manager) janitor() {
	tick := time.NewTicker(time.Hour)
	defer tick.Stop()
	for range tick.C {
		m.db.Exec("DELETE FROM "+tableName+" WHERE expires_at < ?",
			time.Now().UTC().Format(time.RFC3339))
	}
}

type Store struct {
	mgr       *Manager
	Key       string
	Data      *Object
	Modified  bool
	Accessed  bool
	hadCookie bool
}

// Load reads the session named by the request cookie. A cookie whose row is
// missing, expired or corrupt yields an empty store with no key.
func (m *Manager) Load(c *gin.Context) *Store {
	st := &Store{mgr: m, Data: NewObject(), Accessed: true}
	key, err := c.Cookie(cookieName)
	if err != nil || key == "" {
		return st
	}
	st.Key = key
	st.hadCookie = true
	var data, expires string
	row := m.db.Raw("SELECT session_data, expires_at FROM "+tableName+" WHERE session_key = ?", key).Row()
	if err := row.Scan(&data, &expires); err != nil {
		st.Key = ""
		return st
	}
	exp, err := time.Parse(time.RFC3339, expires)
	if err != nil || time.Now().UTC().After(exp) {
		m.drop(key)
		st.Key = ""
		return st
	}
	obj := NewObject()
	if err := obj.UnmarshalJSON([]byte(data)); err != nil {
		m.drop(key)
		st.Key = ""
		return st
	}
	st.Data = obj
	return st
}

func (st *Store) Set(key string, val any) {
	st.Data.Set(key, val)
	st.Modified = true
}

func (st *Store) Delete(key string) bool {
	deleted := st.Data.Delete(key)
	st.Modified = st.Modified || deleted
	return deleted
}

// Finalize persists the store and manages the cookie: an emptied session
// clears it, a modified one is written back with a rolling expiry. status is
// the response code the handler is about to send.
func (m *Manager) Finalize(c *gin.Context, st *Store, status int) {
	if !st.Accessed {
		return
	}
	c.Header("Vary", "Cookie")
	if st.hadCookie && st.Data.Len() == 0 {
		if st.Key != "" {
			m.drop(st.Key)
			st.Key = ""
		}
		http.SetCookie(c.Writer, &http.Cookie{
			Name: cookieName, Value: "", Path: cookiePath, MaxAge: -1,
			Expires: time.Unix(0, 0).UTC(), HttpOnly: true, Secure: m.secure, SameSite: http.SameSiteLaxMode,
		})
		return
	}
	if !st.Modified || st.Data.Len() == 0 || status >= 500 {
		return
	}
	if st.Key == "" {
		st.Key = m.newKey()
	}
	expires := time.Now().UTC().Add(m.age).Format(time.RFC3339)
	data, err := json.Marshal(st.Data)
	if err != nil {
		return
	}
	res := m.db.Exec("UPDATE "+tableName+" SET session_data = ?, expires_at = ? WHERE session_key = ?",
		string(data), expires, st.Key)
	if res.Error != nil {
		return
	}
	if res.RowsAffected == 0 {
		m.db.Exec("INSERT INTO "+tableName+" (session_key, session_data, expires_at) VALUES (?, ?, ?)",
			st.Key, string(data), expires)
	}
	http.SetCookie(c.Writer, &http.Cookie{
		Name: cookieName, Value: st.Key, Path: cookiePath, Expires: time.Now().UTC().Add(m.age),
		HttpOnly: true, Secure: m.secure, SameSite: http.SameSiteLaxMode,
	})
}

func (m *Manager) drop(key string) {
	m.db.Exec("DELETE FROM "+tableName+" WHERE session_key = ?", key)
}

func (m *Manager) newKey() string {
	b := make([]byte, 16)
	if _, err := rand.Read(b); err != nil {
		panic(err)
	}
	return hex.EncodeToString(b)
}

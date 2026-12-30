package auth

import (
	"crypto/rand"
	"encoding/base64"
	"errors"
	"sync"
	"time"

	"github.com/golang-jwt/jwt/v5"
)

type Claims struct {
	UID      int64  `json:"uid"`
	Username string `json:"username"`
	Staff    bool   `json:"staff"`
	Kind     string `json:"kind"` // "access" | "refresh"
	JTI      string `json:"jti"`
	jwt.RegisteredClaims
}

type Manager struct {
	secret      []byte
	accessTTL   time.Duration
	refreshTTL  time.Duration
	mu          sync.Mutex
	revokedJTIs map[string]time.Time
}

func NewManager(secret string, accessTTL, refreshTTL time.Duration) *Manager {
	m := &Manager{
		secret:      []byte(secret),
		accessTTL:   accessTTL,
		refreshTTL:  refreshTTL,
		revokedJTIs: map[string]time.Time{},
	}
	go m.cleanupLoop()
	return m
}

func newJTI() string {
	b := make([]byte, 16)
	rand.Read(b)
	return base64.RawURLEncoding.EncodeToString(b)
}

func (m *Manager) issue(uid int64, username string, staff bool, kind string, ttl time.Duration) (string, time.Time, error) {
	exp := time.Now().UTC().Add(ttl)
	claims := Claims{
		UID: uid, Username: username, Staff: staff, Kind: kind, JTI: newJTI(),
		RegisteredClaims: jwt.RegisteredClaims{
			ExpiresAt: jwt.NewNumericDate(exp),
			IssuedAt:  jwt.NewNumericDate(time.Now().UTC()),
			Issuer:    "tradehub",
		},
	}
	tok, err := jwt.NewWithClaims(jwt.SigningMethodHS256, claims).SignedString(m.secret)
	return tok, exp, err
}

func (m *Manager) IssueAccess(uid int64, username string, staff bool) (string, time.Time, error) {
	return m.issue(uid, username, staff, "access", m.accessTTL)
}

func (m *Manager) IssueRefresh(uid int64, username string, staff bool) (string, time.Time, error) {
	return m.issue(uid, username, staff, "refresh", m.refreshTTL)
}

var ErrInvalidToken = errors.New("invalid token")

func (m *Manager) Parse(raw, wantKind string) (*Claims, error) {
	claims := &Claims{}
	tok, err := jwt.ParseWithClaims(raw, claims, func(t *jwt.Token) (any, error) {
		if _, ok := t.Method.(*jwt.SigningMethodHMAC); !ok {
			return nil, ErrInvalidToken
		}
		return m.secret, nil
	})
	if err != nil || !tok.Valid || claims.Kind != wantKind {
		return nil, ErrInvalidToken
	}
	m.mu.Lock()
	revoked := !claims.ExpiresAt.After(time.Now()) || m.revokedJTIs[claims.JTI].After(time.Now())
	m.mu.Unlock()
	if revoked {
		return nil, ErrInvalidToken
	}
	return claims, nil
}

func (m *Manager) Revoke(jti string, exp time.Time) {
	m.mu.Lock()
	defer m.mu.Unlock()
	m.revokedJTIs[jti] = exp
}

func (m *Manager) cleanupLoop() {
	for range time.Tick(time.Hour) {
		m.mu.Lock()
		now := time.Now()
		for jti, exp := range m.revokedJTIs {
			if exp.Before(now) {
				delete(m.revokedJTIs, jti)
			}
		}
		m.mu.Unlock()
	}
}

package config

import (
	"os"
	"strings"
	"time"
)

type Config struct {
	Addr                string
	DBEngine            string // "sqlite" | "postgres"
	SQLitePath          string
	PostgresDSN         string
	RedisURL            string
	MediaRoot           string
	JWTSecret           string
	JWTAccessTTL        time.Duration
	JWTRefreshTTL       time.Duration
	CommonPasswordsPath string
	CookieSecure        bool
	CORSAllowedOrigin   string
}

func Load() *Config {
	return &Config{
		Addr:                ":" + env("PORT", "8080"),
		DBEngine:            strings.ToLower(env("DB_ENGINE", "sqlite")),
		SQLitePath:          env("SQLITE_PATH", "../data/db.sqlite3"),
		PostgresDSN:         os.Getenv("POSTGRES_DSN"),
		RedisURL:            os.Getenv("REDIS_URL"),
		MediaRoot:           env("MEDIA_ROOT", "../data/media"),
		JWTSecret:           env("JWT_SECRET", "dev-insecure-secret"),
		JWTAccessTTL:        envDuration("JWT_ACCESS_TTL", 15*time.Minute),
		JWTRefreshTTL:       envDuration("JWT_REFRESH_TTL", 7*24*time.Hour),
		CommonPasswordsPath: env("COMMON_PASSWORDS_PATH", "assets/common-passwords.txt.gz"),
		CookieSecure:        env("COOKIE_SECURE", "0") == "1",

		CORSAllowedOrigin: env("CORS_ALLOWED_ORIGIN", "http://localhost:5174"),
	}
}

func envDuration(key string, fallback time.Duration) time.Duration {
	if v := os.Getenv(key); v != "" {
		if d, err := time.ParseDuration(v); err == nil {
			return d
		}
	}
	return fallback
}

func env(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}

package database

import (
	"fmt"

	"github.com/HHSTU-IST/tradehub/server/internal/config"
	"github.com/glebarez/sqlite"
	"gorm.io/gorm"
)

func Open(cfg *config.Config) (*gorm.DB, error) {
	if cfg.DBEngine != "sqlite" {
		return nil, fmt.Errorf("DB_ENGINE=%q not supported by the Go server; sqlite only", cfg.DBEngine)
	}
	// WAL lets readers run while a session/order writer holds the write lock;
	// busy_timeout rides out short lock contention instead of failing.
	// busy_timeout is per-connection, so it must ride the DSN as a _pragma
	// param: a one-off Exec after open only reaches the connection it ran on,
	// not later pooled connections. journal_mode persists in the file, but is
	// set here too so a fresh DB gets WAL on first open.
	dsn := cfg.SQLitePath + "?_pragma=busy_timeout(5000)&_pragma=journal_mode(WAL)"
	db, err := gorm.Open(sqlite.Open(dsn), &gorm.Config{})
	if err != nil {
		return nil, fmt.Errorf("open sqlite %s: %w", cfg.SQLitePath, err)
	}
	return db, nil
}

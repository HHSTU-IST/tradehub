package database

import (
	"fmt"

	"github.com/HHSTU-IST/tradehub/server/internal/config"
	"github.com/glebarez/sqlite"
	"gorm.io/gorm"
)

func Open(cfg *config.Config) (*gorm.DB, error) {
	if cfg.DBEngine != "sqlite" {
		return nil, fmt.Errorf("DB_ENGINE=%q not yet supported by the Go server; sqlite only until Phase 5", cfg.DBEngine)
	}
	db, err := gorm.Open(sqlite.Open(cfg.SQLitePath), &gorm.Config{})
	if err != nil {
		return nil, fmt.Errorf("open sqlite %s: %w", cfg.SQLitePath, err)
	}
	// WAL lets readers run while the session/order writers hold the write
	// lock; busy_timeout rides out short lock contention instead of failing.
	if err := db.Exec("PRAGMA journal_mode = WAL").Error; err != nil {
		return nil, fmt.Errorf("enable WAL: %w", err)
	}
	if err := db.Exec("PRAGMA busy_timeout = 5000").Error; err != nil {
		return nil, fmt.Errorf("set busy_timeout: %w", err)
	}
	return db, nil
}

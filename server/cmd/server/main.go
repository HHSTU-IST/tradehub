package main

import (
	"log"

	"github.com/HHSTU-IST/tradehub/server/internal/config"
	"github.com/HHSTU-IST/tradehub/server/internal/server"
)

func main() {
	cfg := config.Load()
	r, err := server.NewRouter(cfg)
	if err != nil {
		log.Fatal(err)
	}
	log.Printf("tradehub server listening on %s", cfg.Addr)
	if err := r.Run(cfg.Addr); err != nil {
		log.Fatal(err)
	}
}

package service

import (
	"testing"

	"github.com/gin-gonic/gin"
	"github.com/glebarez/sqlite"
	"gorm.io/gorm"
	"gorm.io/gorm/logger"
)

const historyDDL = `CREATE TABLE orders_orderstatushistory (
id INTEGER PRIMARY KEY, order_id INTEGER, status TEXT, note TEXT, created TEXT)`

// TestWechatPayConfirmRollsBackAndCacheFollowsDB drops the history table so
// the confirm transaction must fail: the order row must stay pending and the
// pay cache must not report success. After restoring the table, a retry must
// commit both writes.
func TestWechatPayConfirmRollsBackAndCacheFollowsDB(t *testing.T) {
	db, err := gorm.Open(sqlite.Open("file:payrollback?mode=memory&cache=shared"),
		&gorm.Config{Logger: logger.Default.LogMode(logger.Silent)})
	if err != nil {
		t.Fatalf("open test db: %v", err)
	}
	// The named shared-cache DB survives across runs in one process, so wipe
	// any prior state first: -count=2 must start from a fresh pending order.
	db.Exec(`DROP TABLE IF EXISTS orders_order`)
	db.Exec(`DROP TABLE IF EXISTS orders_orderstatushistory`)
	db.Exec(`CREATE TABLE orders_order (id INTEGER PRIMARY KEY, first_name TEXT,
last_name TEXT, email TEXT, address TEXT, postal_code TEXT, city TEXT,
coupon_code TEXT, discount_amount REAL, status TEXT, status_note TEXT,
created TEXT, updated TEXT, paid INTEGER, coupon_id INTEGER)`)
	db.Exec(historyDDL)
	db.Exec(`INSERT INTO orders_order (id, email, status, status_note, paid, discount_amount, created, updated)
VALUES (1, 'a@b.c', 'pending', '', 0, 0, '2026-01-01 00:00:00', '2026-01-01 00:00:00')`)
	s := NewOrders(db, NewCart(db))
	staff := Actor{Authed: true, Staff: true}

	created := s.WechatPayCreate(staff, 1, map[string]any{})
	if created.Status != 201 {
		t.Fatalf("pay create: got %d, want 201", created.Status)
	}
	otn := created.Body.(gin.H)["out_trade_no"].(string)
	confirmPayload := map[string]any{"out_trade_no": otn}

	db.Exec("DROP TABLE orders_orderstatushistory")
	if r := s.WechatPayConfirm(staff, 1, confirmPayload); r.Status != 500 {
		t.Fatalf("confirm with broken history table: got %d, want 500", r.Status)
	}
	o, err := s.findOrder(1)
	if err != nil || o.Status != "pending" || o.Paid {
		t.Fatalf("failed transaction must roll back the order: %+v err=%v", o, err)
	}
	status := s.WechatPayStatus(staff, 1, ListQuery{})
	if status.Body.(gin.H)["status"] == "success" {
		t.Fatal("pay cache must not report success before the DB write commits")
	}

	db.Exec(historyDDL)
	if r := s.WechatPayConfirm(staff, 1, confirmPayload); r.Status != 200 {
		t.Fatalf("retry confirm: got %d, want 200", r.Status)
	}
	o, _ = s.findOrder(1)
	if o.Status != "paid" || !o.Paid {
		t.Fatalf("retry must commit the order: %+v", o)
	}
	var n int64
	db.Raw("SELECT COUNT(*) FROM orders_orderstatushistory WHERE order_id = 1").Scan(&n)
	if n != 1 {
		t.Fatalf("history rows: got %d, want 1", n)
	}
}

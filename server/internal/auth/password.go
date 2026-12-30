package auth

import (
	"crypto/sha256"
	"crypto/subtle"
	"encoding/base64"
	"fmt"
	"strconv"
	"strings"

	"golang.org/x/crypto/pbkdf2"
)

// PBKDF2Iterations is the cost parameter stored in the hash string.
const PBKDF2Iterations = 1200000

// HashPassword produces the stored hash format
// (pbkdf2_sha256$iterations$salt$b64) so existing rows keep verifying.
func HashPassword(password string, salt string) string {
	dk := pbkdf2.Key([]byte(password), []byte(salt), PBKDF2Iterations, 32, sha256.New)
	return fmt.Sprintf("pbkdf2_sha256$%d$%s$%s", PBKDF2Iterations, salt, base64.StdEncoding.EncodeToString(dk))
}

// VerifyPassword parses "pbkdf2_sha256$iter$salt$b64" and constant-time
// compares against the recomputed key.
func VerifyPassword(encoded, password string) bool {
	parts := strings.Split(encoded, "$")
	if len(parts) != 4 || parts[0] != "pbkdf2_sha256" {
		return false
	}
	iter, err := strconv.Atoi(parts[1])
	if err != nil || iter <= 0 {
		return false
	}
	want, err := base64.StdEncoding.DecodeString(parts[3])
	if err != nil {
		return false
	}
	got := pbkdf2.Key([]byte(password), []byte(parts[2]), iter, len(want), sha256.New)
	return subtle.ConstantTimeCompare(want, got) == 1
}

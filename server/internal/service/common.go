package service

import (
	"math"
	"strings"
)

// isoTime converts the stored SQLite UTC text ("2026-12-30 01:14:18.406900")
// to the JSON timestamp form: ISO 8601 with a "+00:00" offset.
func isoTime(raw string) string {
	s := raw
	if len(s) > 10 && s[10] == ' ' {
		s = s[:10] + "T" + s[11:]
	}
	if !strings.HasSuffix(s, "+00:00") {
		s += "+00:00"
	}
	if i := strings.IndexByte(s, '.'); i != -1 && strings.HasPrefix(s[i+1:], "000000") {
		s = s[:i] + s[i+7:]
	}
	return s
}

// round2 mirrors Python round(x, 2) (half-to-even).
func round2(v float64) float64 {
	return math.RoundToEven(v*100) / 100
}

// pageURL rebuilds the paginator's next/previous links: original query
// pairs (minus page) in request order, page moved to the end.
func pageURL(path, rawQuery string, page int) string {
	var parts []string
	for _, kv := range strings.Split(rawQuery, "&") {
		if kv == "" || strings.HasPrefix(kv, "page=") {
			continue
		}
		parts = append(parts, kv)
	}
	parts = append(parts, "page="+itoa(page))
	return path + "?" + strings.Join(parts, "&")
}

func itoa(n int) string {
	if n == 0 {
		return "0"
	}
	neg := n < 0
	if neg {
		n = -n
	}
	var buf [20]byte
	i := len(buf)
	for n > 0 {
		i--
		buf[i] = byte('0' + n%10)
		n /= 10
	}
	if neg {
		i--
		buf[i] = '-'
	}
	return string(buf[i:])
}

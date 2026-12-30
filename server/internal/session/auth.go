package session

import "strconv"

// userIDKey holds the authenticated user's id for server-side sessions.
const userIDKey = "user_id"

// AuthUserID returns the user bound to this session, if any.
func (st *Store) AuthUserID() (int64, bool) {
	v, ok := st.Data.Get(userIDKey)
	if !ok {
		return 0, false
	}
	switch t := v.(type) {
	case string:
		n, err := strconv.ParseInt(t, 10, 64)
		return n, err == nil
	case int64:
		return t, true
	case int:
		return int64(t), true
	default:
		return Int64(v)
	}
}

// Login binds the session to a user. Re-authenticating as the same user keeps
// the current key; switching users flushes the row; an anonymous session
// cycles to a fresh key while keeping its data (e.g. the cart), which
// Finalize then persists.
func (st *Store) Login(userID int64) {
	if uid, ok := st.AuthUserID(); ok {
		if uid != userID {
			st.dropRow()
			st.Data = NewObject()
		}
	} else {
		st.dropRow()
	}
	st.Set(userIDKey, strconv.FormatInt(userID, 10))
}

// Logout flushes the session: the row is dropped and the cookie comes back
// empty.
func (st *Store) Logout() {
	st.dropRow()
	st.Data = NewObject()
	st.Modified = true
}

func (st *Store) dropRow() {
	if st.Key != "" {
		st.mgr.drop(st.Key)
		st.Key = ""
	}
}

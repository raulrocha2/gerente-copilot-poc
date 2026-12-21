package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"path/filepath"
	"strings"
	"sync"
	"testing"
	"time"
)

func fixedStore(t *testing.T) *Store {
	t.Helper()
	s, err := OpenStore(filepath.Join(t.TempDir(), "test.db"), func() time.Time { return time.Date(2026, 12, 16, 12, 0, 0, 0, time.UTC) })
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { s.db.Close() })
	return s
}
func proposal(tid string) Proposal {
	return Proposal{"cli-001", tid, "Possível duplicidade", strings.Repeat("s", 32), opaque()}
}
func authorized(t *testing.T, s *Store, p Proposal) WriteArgs {
	t.Helper()
	token, err := s.Approve(p)
	if err != nil {
		t.Fatal(err)
	}
	return WriteArgs{p, token}
}
func setTransaction(t *testing.T, s *Store, update func(*Transaction)) {
	t.Helper()
	v, err := readJSON[Transaction](s.db.QueryRow("SELECT data FROM transactions WHERE id='tx-1002'"))
	if err != nil {
		t.Fatal(err)
	}
	update(&v)
	b, _ := json.Marshal(v)
	if _, err = s.db.Exec("UPDATE transactions SET data=? WHERE id=?", string(b), v.ID); err != nil {
		t.Fatal(err)
	}
}
func TestEligibility(t *testing.T) {
	tests := []struct {
		name, tid string
		eligible  bool
	}{{"duplicate", "tx-1002", true}, {"old", "tx-1003", false}, {"pending injection", "tx-1004", false}, {"existing", "tx-1005", false}, {"eligible injection", "tx-1006", true}, {"refunded", "tx-1007", false}}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			s := fixedStore(t)
			e, err := s.CheckEligibility("cli-001", tt.tid)
			if err != nil || e.Eligible != tt.eligible {
				t.Fatalf("%+v %v", e, err)
			}
		})
	}
}
func TestBoundaryDatesAndValues(t *testing.T) {
	for _, tt := range []struct {
		name   string
		days   int
		amount int64
		want   bool
	}{{"90 days", -90, 100, true}, {"91 days", -91, 100, false}, {"future", 1, 100, false}, {"zero", -1, 0, false}, {"negative", -1, -1, false}} {
		t.Run(tt.name, func(t *testing.T) {
			s := fixedStore(t)
			setTransaction(t, s, func(v *Transaction) {
				v.Date = s.now().In(brazil()).AddDate(0, 0, tt.days).Format("2006-01-02")
				v.AmountCents = tt.amount
			})
			e, err := s.CheckEligibility("cli-001", "tx-1002")
			if err != nil || e.Eligible != tt.want {
				t.Fatalf("%+v %v", e, err)
			}
		})
	}
}
func TestCalendarDayInBrazil(t *testing.T) {
	s := fixedStore(t)
	s.now = func() time.Time { return time.Date(2026, 12, 17, 1, 0, 0, 0, time.UTC) }
	setTransaction(t, s, func(v *Transaction) { v.Date = "2026-12-16" })
	e, err := s.CheckEligibility("cli-001", "tx-1002")
	if err != nil || e.AgeDays != 0 {
		t.Fatalf("%+v %v", e, err)
	}
}
func TestOwnershipAndLimits(t *testing.T) {
	s := fixedStore(t)
	if _, e := s.CheckEligibility("cli-002", "tx-1002"); e == nil {
		t.Fatal("cross client read")
	}
	if _, e := s.GetCase("cli-002", "case-0999"); e == nil {
		t.Fatal("cross client case")
	}
	for _, v := range []int{0, -1, 51} {
		if _, e := s.RecentTransactions("cli-001", v); e == nil {
			t.Fatal("invalid limit")
		}
	}
}
func TestApprovalRequiredAndPayloadBinding(t *testing.T) {
	s := fixedStore(t)
	p := proposal("tx-1002")
	if _, e := s.OpenDispute(WriteArgs{Proposal: p}); e == nil {
		t.Fatal("missing approval accepted")
	}
	a := authorized(t, s, p)
	for _, mutation := range []func(*WriteArgs){func(v *WriteArgs) { v.Reason = "Outro motivo" }, func(v *WriteArgs) { v.TransactionID = "tx-1001" }, func(v *WriteArgs) { v.SessionID = opaque() }, func(v *WriteArgs) { v.IdempotencyKey = opaque() }} {
		b := a
		mutation(&b)
		if _, e := s.OpenDispute(b); e == nil {
			t.Fatal("modified proposal accepted")
		}
	}
	if _, e := s.OpenDispute(a); e != nil {
		t.Fatal(e)
	}
}
func TestExpiredApproval(t *testing.T) {
	s := fixedStore(t)
	a := authorized(t, s, proposal("tx-1002"))
	now := s.now()
	s.now = func() time.Time { return now.Add(5 * time.Minute) }
	if _, e := s.OpenDispute(a); e == nil {
		t.Fatal("expired approval")
	}
}
func TestRevalidateAfterApproval(t *testing.T) {
	s := fixedStore(t)
	a := authorized(t, s, proposal("tx-1002"))
	setTransaction(t, s, func(v *Transaction) { v.Status = "refunded" })
	if _, e := s.OpenDispute(a); e == nil {
		t.Fatal("stale eligibility accepted")
	}
}
func TestIdempotencyAndConflict(t *testing.T) {
	s := fixedStore(t)
	a := authorized(t, s, proposal("tx-1002"))
	c, e := s.OpenDispute(a)
	if e != nil {
		t.Fatal(e)
	}
	again, e := s.OpenDispute(a)
	if e != nil || again.ID != c.ID {
		t.Fatalf("retry: %+v %v", again, e)
	}
	a.Reason = "Novo motivo"
	if _, e = s.OpenDispute(a); e == nil {
		t.Fatal("key reused for different payload")
	}
}
func TestConcurrentWrites(t *testing.T) {
	s := fixedStore(t)
	a := authorized(t, s, proposal("tx-1002"))
	b := authorized(t, s, proposal("tx-1002"))
	var wg sync.WaitGroup
	results := make(chan error, 2)
	for _, v := range []WriteArgs{a, b} {
		wg.Add(1)
		go func(v WriteArgs) { defer wg.Done(); _, err := s.OpenDispute(v); results <- err }(v)
	}
	wg.Wait()
	close(results)
	success := 0
	for err := range results {
		if err == nil {
			success++
		}
	}
	if success != 1 {
		t.Fatalf("success=%d", success)
	}
}
func TestConcurrentRetry(t *testing.T) {
	s := fixedStore(t)
	a := authorized(t, s, proposal("tx-1002"))
	var wg sync.WaitGroup
	ids := make(chan string, 8)
	for i := 0; i < 8; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			c, e := s.OpenDispute(a)
			if e != nil {
				t.Error(e)
			}
			ids <- c.ID
		}()
	}
	wg.Wait()
	close(ids)
	id := ""
	for v := range ids {
		if id != "" && v != id {
			t.Fatal("different case IDs")
		}
		id = v
	}
}
func TestPersistenceAndSeed(t *testing.T) {
	path := filepath.Join(t.TempDir(), "persist.db")
	s, e := OpenStore(path, nil)
	if e != nil {
		t.Fatal(e)
	}
	a := authorized(t, s, proposal("tx-1002"))
	c, e := s.OpenDispute(a)
	if e != nil {
		t.Fatal(e)
	}
	s.db.Close()
	s, e = OpenStore(path, nil)
	if e != nil {
		t.Fatal(e)
	}
	defer s.db.Close()
	again, e := s.OpenDispute(a)
	if e != nil || again.ID != c.ID {
		t.Fatalf("lost operation: %+v %v", again, e)
	}
	var count int
	s.db.QueryRow("SELECT count(*) FROM transactions").Scan(&count)
	if count != 21 {
		t.Fatalf("seed duplicated: %d", count)
	}
}
func TestReasonValidation(t *testing.T) {
	s := fixedStore(t)
	for _, reason := range []string{"", "  motivo", strings.Repeat("á", 281)} {
		p := proposal("tx-1002")
		p.Reason = reason
		if _, e := s.Approve(p); e == nil {
			t.Fatal("invalid reason")
		}
	}
}
func TestHTTPAuthentication(t *testing.T) {
	s := fixedStore(t)
	h := handler(s, "mcp-secret", "approval-secret")
	for _, path := range []string{"/mcp", "/internal/approvals"} {
		r := httptest.NewRequest("POST", path, strings.NewReader("{}"))
		w := httptest.NewRecorder()
		h.ServeHTTP(w, r)
		if w.Code != 401 {
			t.Fatal(w.Code)
		}
	}
	r := httptest.NewRequest("POST", "/mcp", strings.NewReader("{}"))
	r.Header.Set("Authorization", "Bearer mcp-secret")
	r.Header.Set("Origin", "https://untrusted.example")
	w := httptest.NewRecorder()
	h.ServeHTTP(w, r)
	if w.Code != 403 {
		t.Fatal(w.Code)
	}
	r = httptest.NewRequest("POST", "/internal/approvals", strings.NewReader("{}"))
	r.Header.Set("Authorization", "Bearer mcp-secret")
	w = httptest.NewRecorder()
	h.ServeHTTP(w, r)
	if w.Code != 401 {
		t.Fatal("MCP credential must not approve")
	}
}
func rpcTest(t *testing.T, h http.Handler, method string, params any) map[string]any {
	t.Helper()
	b, _ := json.Marshal(map[string]any{"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
	r := httptest.NewRequest("POST", "/mcp", bytes.NewReader(b))
	r.Header.Set("Authorization", "Bearer mcp-secret")
	r.Header.Set("Content-Type", "application/json")
	r.Header.Set("Accept", "application/json, text/event-stream")
	w := httptest.NewRecorder()
	h.ServeHTTP(w, r)
	if w.Code != 200 {
		t.Fatalf("HTTP %d: %s", w.Code, w.Body.String())
	}
	var v map[string]any
	if e := json.Unmarshal(w.Body.Bytes(), &v); e != nil {
		t.Fatal(e)
	}
	return v
}
func TestMCPProtocolAndSchemas(t *testing.T) {
	s := fixedStore(t)
	h := handler(s, "mcp-secret", "approval-secret")
	v := rpcTest(t, h, "initialize", map[string]any{"protocolVersion": "2025-06-18", "capabilities": map[string]any{}, "clientInfo": map[string]string{"name": "test", "version": "1"}})
	if v["result"] == nil {
		t.Fatalf("%v", v)
	}
	v = rpcTest(t, h, "tools/list", map[string]any{})
	if !strings.Contains(fmt.Sprint(v), "check_dispute_eligibility") {
		t.Fatal(v)
	}
	for _, a := range []map[string]any{{"client_id": "cli-001", "limit": 1.5}, {"client_id": "cli-001", "limit": 5, "extra": true}, {"limit": 5}, {"client_id": "cli-001", "limit": 51}} {
		v = rpcTest(t, h, "tools/call", map[string]any{"name": "get_recent_transactions", "arguments": a})
		result, _ := v["result"].(map[string]any)
		if v["error"] == nil && result["isError"] != true {
			t.Fatalf("invalid arguments accepted: %v -> %v", a, v)
		}
	}
	v = rpcTest(t, h, "tools/call", map[string]any{"name": "get_client_profile", "arguments": map[string]any{"client_id": "cli-001"}})
	if !strings.Contains(fmt.Sprint(v), "Mariana Costa") {
		t.Fatal(v)
	}
	v = rpcTest(t, h, "tools/call", map[string]any{"name": "unknown", "arguments": map[string]any{}})
	if v["error"] == nil {
		t.Fatal("unknown tool accepted")
	}
}

func TestListCasesByClient(t *testing.T) {
	s := fixedStore(t)
	cases, err := s.ListCases("cli-002")
	if err != nil || len(cases) != 2 {
		t.Fatalf("expected seeded disputes: %+v %v", cases, err)
	}
	created, err := s.OpenDispute(authorized(t, s, proposal("tx-1002")))
	if err != nil {
		t.Fatal(err)
	}
	cases, err = s.ListCases("cli-001")
	if err != nil || len(cases) != 4 || cases[0].ID != created.ID {
		t.Fatalf("expected newest first: %+v %v", cases, err)
	}
	for _, c := range cases {
		if c.ClientID != "cli-001" {
			t.Fatal("cross-client case leaked")
		}
	}
	cases, err = s.ListCases("cli-002")
	if err != nil || len(cases) != 2 {
		t.Fatal("cross-client list leaked")
	}
	if _, err = s.ListCases("unknown"); err == nil {
		t.Fatal("unknown client accepted")
	}
}

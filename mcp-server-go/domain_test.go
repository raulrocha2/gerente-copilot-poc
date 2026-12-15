package main

import (
	"encoding/json"
	"strings"
	"testing"
	"time"
)

func fixedStore() *Store {
	now := time.Date(2026, 12, 15, 12, 0, 0, 0, time.UTC)
	return NewStore(func() time.Time { return now })
}

func TestEligibleDuplicate(t *testing.T) {
	e, err := fixedStore().CheckEligibility("cli-001", "tx-1002")
	if err != nil || !e.Eligible {
		t.Fatalf("expected eligible, got %+v err=%v", e, err)
	}
	joined := strings.Join(e.Reasons, " ")
	if !strings.Contains(joined, "duplicidade") {
		t.Fatalf("expected duplicate signal, got %q", joined)
	}
}

func TestIneligibleTooOld(t *testing.T) {
	e, _ := fixedStore().CheckEligibility("cli-001", "tx-1003")
	if e.Eligible {
		t.Fatalf("120-day transaction must be ineligible: %+v", e)
	}
}

func TestIneligiblePendingAndAlreadyDisputed(t *testing.T) {
	s := fixedStore()
	if e, _ := s.CheckEligibility("cli-001", "tx-1004"); e.Eligible {
		t.Fatal("pending transaction must be ineligible")
	}
	if e, _ := s.CheckEligibility("cli-001", "tx-1005"); e.Eligible {
		t.Fatal("already-disputed transaction must be ineligible")
	}
}

func TestOpenDisputeRevalidates(t *testing.T) {
	s := fixedStore()
	if _, err := s.OpenDispute("cli-001", "tx-1003", "teste"); err == nil {
		t.Fatal("server must refuse opening an ineligible dispute")
	}
	c, err := s.OpenDispute("cli-001", "tx-1002", "duplicidade")
	if err != nil || c.Status != "open" {
		t.Fatalf("expected open case, got %+v err=%v", c, err)
	}
	if _, err := s.OpenDispute("cli-001", "tx-1002", "de novo"); err == nil {
		t.Fatal("second dispute for same transaction must be refused")
	}
}

func TestMCPProtocol(t *testing.T) {
	s := &server{store: fixedStore()}
	resp := s.handle(rpcRequest{JSONRPC: "2.0", ID: json.RawMessage("1"), Method: "tools/list"})
	b, _ := json.Marshal(resp)
	if !strings.Contains(string(b), "check_dispute_eligibility") {
		t.Fatalf("tools/list missing tool: %s", b)
	}
	resp = s.handle(rpcRequest{JSONRPC: "2.0", ID: json.RawMessage("2"), Method: "tools/call",
		Params: json.RawMessage(`{"name":"get_client_profile","arguments":{"client_id":"cli-001"}}`)})
	b, _ = json.Marshal(resp)
	if !strings.Contains(string(b), "Mariana Exemplo") || strings.Contains(string(b), "456.789-01") {
		t.Fatalf("profile must be masked fictitious data: %s", b)
	}
}

package main

import (
	"strings"
	"testing"
)

func TestReissueSeedMigrationLeavesClientsAvailable(t *testing.T) {
	s := fixedStore(t)
	for _, id := range []string{"cli-101", "cli-103"} {
		protocols, err := s.ListCustomerProtocols(id)
		if err != nil {
			t.Fatal(err)
		}
		for _, p := range protocols {
			if p.Type == "card_reissue" {
				t.Fatalf("%s still has reissue", id)
			}
		}
	}
	protocols, err := s.ListCustomerProtocols("cli-102")
	if err != nil {
		t.Fatal(err)
	}
	found := false
	for _, p := range protocols {
		if p.ID == "req-4001" {
			found = true
		}
	}
	if !found {
		t.Fatal("other seeded request removed")
	}
}
func TestReissueApprovalIdempotencyAndDuplicate(t *testing.T) {
	s := fixedStore(t)
	p := ReissueRequest{"cli-101", "Cartão danificado", strings.Repeat("s", 64), opaque()[:32]}
	if _, err := s.OpenReissue(ReissueWrite{ReissueRequest: p}); err == nil {
		t.Fatal("missing approval")
	}
	token, err := s.ApproveReissue(p)
	if err != nil {
		t.Fatal(err)
	}
	altered := p
	altered.Reason = "Cartão perdido"
	if _, err := s.OpenReissue(ReissueWrite{altered, token}); err == nil {
		t.Fatal("mismatched reason accepted")
	}
	first, err := s.OpenReissue(ReissueWrite{p, token})
	if err != nil {
		t.Fatal(err)
	}
	second, err := s.OpenReissue(ReissueWrite{p, token})
	if err != nil || first.ID != second.ID {
		t.Fatalf("retry %v %v", second, err)
	}
	p.IdempotencyKey = opaque()[:32]
	token, err = s.ApproveReissue(p)
	if err != nil {
		t.Fatal(err)
	}
	if _, err := s.OpenReissue(ReissueWrite{p, token}); err == nil {
		t.Fatal("duplicate active request accepted")
	}
}

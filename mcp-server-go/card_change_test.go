package main

import (
	"strings"
	"testing"
)

func TestCardChangeRequiresApprovalAndIsIdempotent(t *testing.T) {
	s := fixedStore(t)
	p := CardChangeRequest{"cli-101", "viajante-milhas", strings.Repeat("s", 64), opaque()[:32]}
	if _, err := s.OpenCardChange(CardChangeWrite{CardChangeRequest: p}); err == nil {
		t.Fatal("missing approval")
	}
	token, err := s.ApproveCardChange(p)
	if err != nil {
		t.Fatal(err)
	}
	changed := p
	changed.TargetCardID = "cotidiano-cashback"
	if _, err := s.OpenCardChange(CardChangeWrite{changed, token}); err == nil {
		t.Fatal("approval accepted for different target")
	}
	first, err := s.OpenCardChange(CardChangeWrite{p, token})
	if err != nil {
		t.Fatal(err)
	}
	second, err := s.OpenCardChange(CardChangeWrite{p, token})
	if err != nil || second.ID != first.ID {
		t.Fatalf("retry: %+v %v", second, err)
	}
	protocols, err := s.ListCustomerProtocols("cli-101")
	if err != nil {
		t.Fatal(err)
	}
	found := 0
	for _, item := range protocols {
		if item.ID == first.ID {
			found++
		}
	}
	if found != 1 {
		t.Fatalf("found %d copies", found)
	}
	cards, err := s.ListCardClients()
	if err != nil {
		t.Fatal(err)
	}
	for _, c := range cards {
		if c.ID == "cli-101" && c.CurrentCardID != "essencial" {
			t.Fatal("card changed before approval")
		}
	}
}
func TestCardChangeRejectsInvalidDestination(t *testing.T) {
	s := fixedStore(t)
	for _, target := range []string{"essencial", "unknown"} {
		_, err := s.ApproveCardChange(CardChangeRequest{"cli-101", target, strings.Repeat("s", 64), opaque()[:32]})
		if err == nil {
			t.Fatal("accepted", target)
		}
	}
}

func TestCardChangeRejectsExistingRequest(t *testing.T) {
	s := fixedStore(t)
	p := CardChangeRequest{"cli-103", "cotidiano-cashback", strings.Repeat("s", 64), opaque()[:32]}
	token, err := s.ApproveCardChange(p)
	if err != nil {
		t.Fatal(err)
	}
	if _, err = s.OpenCardChange(CardChangeWrite{p, token}); err == nil {
		t.Fatal("duplicate active request accepted")
	}
}

package main

import "testing"

func TestCustomerProtocolsByClient(t *testing.T) {
	s := fixedStore(t)
	for _, id := range []string{"cli-001", "cli-002", "cli-101", "cli-102", "cli-103"} {
		protocols, err := s.ListCustomerProtocols(id)
		want := 4
		if id == "cli-001" {
			want = 5
		} else if id == "cli-101" || id == "cli-103" {
			want = 3
			if id == "cli-101" {
				want = 2
			}
		} // Existing contestation remains.
		if err != nil || len(protocols) != want {
			t.Fatalf("%s: protocols=%+v err=%v", id, protocols, err)
		}
		types := map[string]int{}
		for _, p := range protocols {
			if p.ClientID != id || p.Status != "open" && p.Status != "under_review" {
				t.Fatalf("unexpected protocol for %s: %+v", id, p)
			}
			types[p.Type]++
			if p.Type == "purchase_dispute" && p.TransactionID == "" {
				t.Fatalf("dispute without transaction: %+v", p)
			}
			if p.Type == "card_change" && (p.CurrentCardID == "" || p.RequestedCardID == "") {
				t.Fatalf("card change request without card context: %+v", p)
			}
		}
		reissues := 1
		if id == "cli-101" || id == "cli-103" {
			reissues = 0
		}
		changes := 1
		if id == "cli-101" {
			changes = 0
		}
		if types["purchase_dispute"] != want-reissues-changes || types["card_reissue"] != reissues || types["card_change"] != changes {
			t.Fatalf("unexpected protocol types for %s: %+v", id, types)
		}
	}
	if _, err := s.ListCustomerProtocols("cli-999"); err == nil {
		t.Fatal("unknown client protocols accepted")
	}
	ranking, err := s.RankCards("cli-102")
	if err != nil || ranking.CurrentCardID != "cotidiano-cashback" {
		t.Fatalf("pending request changed current card: %+v %v", ranking, err)
	}
}

func TestProtocolPagination(t *testing.T) {
	s := fixedStore(t)
	first, err := s.ListCustomerProtocols("cli-001", 2, 0)
	if err != nil || len(first) != 2 {
		t.Fatalf("first page: %v %v", first, err)
	}
	second, err := s.ListCustomerProtocols("cli-001", 2, 2)
	if err != nil || len(second) != 2 || first[0].ID == second[0].ID {
		t.Fatalf("second page: %v %v", second, err)
	}
	if _, err := s.ListCustomerProtocols("cli-001", 101, 0); err == nil {
		t.Fatal("invalid limit accepted")
	}
}

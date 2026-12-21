package main

import "testing"

func TestCustomerProtocolsByClient(t *testing.T) {
	s := fixedStore(t)
	for _, id := range []string{"cli-001", "cli-002", "cli-101", "cli-102", "cli-103"} {
		protocols, err := s.ListCustomerProtocols(id)
		want := 4
		if id == "cli-001" {
			want = 5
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
		if types["purchase_dispute"] != want-2 || types["card_reissue"] != 1 || types["card_change"] != 1 {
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

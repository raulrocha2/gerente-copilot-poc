package main

import (
	"path/filepath"
	"testing"
	"time"
)

func TestCardRecommendationsAndHistory(t *testing.T) {
	s := fixedStore(t)
	clients, err := s.ListCardClients()
	if err != nil || len(clients) != 5 {
		t.Fatalf("clients: %v %v", clients, err)
	}
	expected := map[string]string{"cli-101": "global-cashback", "cli-102": "viajante-milhas", "cli-103": "essencial"}
	current := map[string]string{"cli-001": "essencial", "cli-002": "essencial", "cli-101": "essencial", "cli-102": "cotidiano-cashback", "cli-103": "essencial"}
	for _, client := range clients {
		ranking, err := s.RankCards(client.ID)
		if err != nil {
			t.Fatal(err)
		}
		if client.CurrentCardID != current[client.ID] || ranking.CurrentCardID != client.CurrentCardID {
			t.Fatalf("current card for %s: %+v", client.ID, client)
		}
		if want, ok := expected[client.ID]; ok && ranking.RecommendedID != want {
			t.Fatalf("%s: got %s want %s", client.ID, ranking.RecommendedID, expected[client.ID])
		}
		if client.ID == "cli-103" && ranking.EstimatedGainCents != 0 {
			t.Fatal("no gain should be shown when keeping the current card")
		}
		if (client.ID == "cli-101" || client.ID == "cli-102") && ranking.EstimatedGainCents <= 0 {
			t.Fatal("card change must have positive estimated gain")
		}
		if ranking.Profile.SettledCount == 0 || len(ranking.Profile.Monthly) != 12 || len(ranking.Cards) != 4 {
			t.Fatalf("incomplete profile: %+v", ranking.Profile)
		}
		page, err := s.ListCardEvents(client.ID, 20, 0, "", "")
		if err != nil || page["total"] != 144 || len(page["events"].([]CardEvent)) != 20 {
			t.Fatalf("history: %v %v", page, err)
		}
		if ranking.Profile.SettledCount >= 144 {
			t.Fatal("pending/refunded events were included")
		}
	}
	if _, err := s.ListCardEvents("cli-101", 20, 0, "unknown", ""); err == nil {
		t.Fatal("invalid category accepted")
	}
}

func TestCardMigrationPreservesCases(t *testing.T) {
	path := filepath.Join(t.TempDir(), "test.db")
	now := func() time.Time { return time.Date(2026, 12, 16, 12, 0, 0, 0, time.UTC) }
	s, err := OpenStore(path, now)
	if err != nil {
		t.Fatal(err)
	}
	cases, err := s.ListCases("cli-001")
	if err != nil || len(cases) != 3 {
		t.Fatalf("before reopen: %v %v", cases, err)
	}
	s.db.Close()
	s, err = OpenStore(path, now)
	if err != nil {
		t.Fatal(err)
	}
	defer s.db.Close()
	cases, err = s.ListCases("cli-001")
	foundOriginal := false
	for _, c := range cases {
		if c.ID == "case-0999" {
			foundOriginal = true
		}
	}
	if err != nil || len(cases) != 3 || !foundOriginal {
		t.Fatalf("after reopen: %v %v", cases, err)
	}
	page, err := s.ListCardEvents("cli-101", 20, 0, "", "")
	if err != nil || page["total"] != 144 {
		t.Fatalf("migration duplicated data: %v %v", page, err)
	}
	for _, id := range []string{"cli-001", "cli-002", "cli-101", "cli-102", "cli-103"} {
		if _, err := s.GetClient(id); err != nil {
			t.Fatalf("missing unified client %s: %v", id, err)
		}
		page, err := s.ListCardEvents(id, 20, 0, "", "")
		if err != nil || page["total"] != 144 {
			t.Fatalf("unified history %s: %v %v", id, page, err)
		}
	}
	for id, txid := range map[string]string{"cli-101": "tx-3001", "cli-102": "tx-4001", "cli-103": "tx-5001"} {
		txs, err := s.RecentTransactions(id, 50)
		foundOriginal := false
		for _, tx := range txs {
			if tx.ID == txid {
				foundOriginal = true
			}
		}
		if err != nil || len(txs) != 3 || !foundOriginal {
			t.Fatalf("unified transactions %s: %v %v", id, txs, err)
		}
	}
}

func TestCardRankingWithoutHistory(t *testing.T) {
	s := fixedStore(t)
	defer s.db.Close()
	if _, err := s.db.Exec("DELETE FROM card_events WHERE client_id=?", "cli-101"); err != nil {
		t.Fatal(err)
	}
	ranking, err := s.RankCards("cli-101")
	if err != nil || ranking.RecommendedID != "" || ranking.Profile.SettledCount != 0 {
		t.Fatalf("missing history should not recommend: %+v %v", ranking, err)
	}
}

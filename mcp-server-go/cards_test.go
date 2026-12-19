package main

import (
	"path/filepath"
	"testing"
	"time"
)

func TestCardRecommendationsAndHistory(t *testing.T) {
	s := fixedStore(t)
	clients, err := s.ListCardClients()
	if err != nil || len(clients) != 3 {
		t.Fatalf("clients: %v %v", clients, err)
	}
	expected := map[string]string{"cli-101": "global-cashback", "cli-102": "viajante-milhas", "cli-103": "essencial"}
	for _, client := range clients {
		ranking, err := s.RankCards(client.ID, client.Preference)
		if err != nil {
			t.Fatal(err)
		}
		if ranking.RecommendedID != expected[client.ID] {
			t.Fatalf("%s: got %s want %s", client.ID, ranking.RecommendedID, expected[client.ID])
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
	if _, err := s.RankCards("cli-101", "unknown"); err == nil {
		t.Fatal("invalid preference accepted")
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
	if err != nil || len(cases) != 1 {
		t.Fatalf("before reopen: %v %v", cases, err)
	}
	s.db.Close()
	s, err = OpenStore(path, now)
	if err != nil {
		t.Fatal(err)
	}
	defer s.db.Close()
	cases, err = s.ListCases("cli-001")
	if err != nil || len(cases) != 1 || cases[0].ID != "case-0999" {
		t.Fatalf("after reopen: %v %v", cases, err)
	}
	page, err := s.ListCardEvents("cli-101", 20, 0, "", "")
	if err != nil || page["total"] != 144 {
		t.Fatalf("migration duplicated data: %v %v", page, err)
	}
}

func TestCardRankingRespectsPreferenceAndMissingHistory(t *testing.T) {
	s := fixedStore(t)
	defer s.db.Close()
	ranking, err := s.RankCards("cli-101", "no_fee")
	if err != nil || ranking.RecommendedID != "essencial" {
		t.Fatalf("no-fee preference: %s %v", ranking.RecommendedID, err)
	}
	if _, err := s.db.Exec("DELETE FROM card_events WHERE client_id=?", "cli-101"); err != nil {
		t.Fatal(err)
	}
	ranking, err = s.RankCards("cli-101", "cashback")
	if err != nil || ranking.RecommendedID != "" || ranking.Profile.SettledCount != 0 {
		t.Fatalf("missing history should not recommend: %+v %v", ranking, err)
	}
}

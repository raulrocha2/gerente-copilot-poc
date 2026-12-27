package main

import (
	"encoding/json"
	"strings"
	"testing"
)

func TestSingleSeedCardChangeMigrationPreservesLiveRequests(t *testing.T) {
	s := fixedStore(t)
	proposal := CardChangeRequest{"cli-101", "global-cashback", strings.Repeat("s", 64), opaque()[:32]}
	token, err := s.ApproveCardChange(proposal)
	if err != nil {
		t.Fatal(err)
	}
	created, err := s.OpenCardChange(CardChangeWrite{proposal, token})
	if err != nil {
		t.Fatal(err)
	}

	// Simulate an existing database that has not yet applied version 7. An
	// edited seed row must be preserved alongside requests created in chat.
	if _, err := s.db.Exec("DELETE FROM schema_version WHERE version=7"); err != nil {
		t.Fatal(err)
	}
	edited := CustomerProtocol{"req-4002", "cli-102", "card_change", "open", "Pedido revisado pelo gerente", "2026-12-16T12:00:00Z", "", "cotidiano-cashback", "viajante-milhas"}
	data, err := json.Marshal(edited)
	if err != nil {
		t.Fatal(err)
	}
	if _, err := s.db.Exec("INSERT INTO service_requests(id,client_id,status,data) VALUES(?,?,?,?)", edited.ID, edited.ClientID, edited.Status, string(data)); err != nil {
		t.Fatal(err)
	}
	if err := s.migrate(); err != nil {
		t.Fatal(err)
	}
	for _, check := range []struct{ clientID, requestID string }{{"cli-101", created.ID}, {"cli-102", edited.ID}} {
		protocols, err := s.ListCustomerProtocols(check.clientID)
		if err != nil {
			t.Fatal(err)
		}
		found := false
		for _, item := range protocols {
			if item.ID == check.requestID {
				found = true
			}
		}
		if !found {
			t.Fatalf("live request %s was removed", check.requestID)
		}
	}
}

package main

import "testing"

func TestDemoCardChangeMigrationPreservesOtherProtocols(t *testing.T) {
	s := fixedStore(t)
	fernanda, err := s.ListCustomerProtocols("cli-101")
	if err != nil {
		t.Fatal(err)
	}
	cases := 0
	for _, p := range fernanda {
		if p.ID == "req-3002" {
			t.Fatal("seeded card change remains")
		}
		if p.Type == "purchase_dispute" {
			cases++
		}
	}
	if cases != 2 {
		t.Fatalf("preserved %d disputes, want 2", cases)
	}
	ricardo, err := s.ListCustomerProtocols("cli-102")
	if err != nil {
		t.Fatal(err)
	}
	found := false
	for _, p := range ricardo {
		if p.ID == "req-4002" {
			found = true
		}
	}
	if !found {
		t.Fatal("unrelated card change removed")
	}
	// Applying the migration again must not change the live dataset.
	if err := s.migrate(); err != nil {
		t.Fatal(err)
	}
	repeat, err := s.ListCustomerProtocols("cli-101")
	if err != nil || len(repeat) != len(fernanda) {
		t.Fatalf("migration repeated: %v %v", repeat, err)
	}
}

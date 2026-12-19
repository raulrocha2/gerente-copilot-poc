package main

import (
	"database/sql"
	"encoding/json"
	"fmt"
)

// Version 3 enriches existing customers without changing transaction or case IDs.
func (s *Store) migrateUnifiedClients(tx *sql.Tx) error {
	var n int
	if err := tx.QueryRow("SELECT count(*) FROM schema_version WHERE version=3").Scan(&n); err != nil {
		return err
	}
	if n != 0 {
		return nil
	}
	current := map[string]string{
		"cli-001": "essencial", "cli-002": "essencial",
		"cli-101": "essencial", "cli-102": "cotidiano-cashback", "cli-103": "essencial",
	}
	for id, cardID := range current {
		if _, err := tx.Exec("UPDATE card_clients SET data=json_set(data,'$.current_card_id',?) WHERE id=?", cardID, id); err != nil {
			return err
		}
	}
	for _, c := range []CardClient{{"cli-001", "Mariana Costa", current["cli-001"]}, {"cli-002", "Carlos Almeida", current["cli-002"]}} {
		data, _ := json.Marshal(c)
		if _, err := tx.Exec("INSERT INTO card_clients(id,data) VALUES(?,?)", c.ID, string(data)); err != nil {
			return err
		}
	}
	anchor := s.now().In(brazil())
	for _, id := range []string{"cli-001", "cli-002"} {
		for monthOffset := 11; monthOffset >= 0; monthOffset-- {
			month := anchor.AddDate(0, -monthOffset, 0)
			for day := 0; day < 12; day++ {
				event := cardEventFor(id, month, day)
				if monthOffset == 0 && day+1 > anchor.Day() {
					event.Date = fmt.Sprintf("%04d-%02d-%02d", month.Year(), month.Month(), anchor.Day())
				}
				data, _ := json.Marshal(event)
				if _, err := tx.Exec("INSERT INTO card_events(id,client_id,date,category,status,data) VALUES(?,?,?,?,?,?)", event.ID, event.ClientID, event.Date, event.Category, event.Status, string(data)); err != nil {
					return err
				}
			}
		}
	}
	for _, c := range []Client{
		{"cli-101", "Fernanda Lima", "Personnalité", "**** 3101"},
		{"cli-102", "Ricardo Nogueira", "Personnalité", "**** 3102"},
		{"cli-103", "Beatriz Oliveira", "Varejo", "**** 3103"},
	} {
		data, _ := json.Marshal(c)
		if _, err := tx.Exec("INSERT INTO clients(id,data) VALUES(?,?)", c.ID, string(data)); err != nil {
			return err
		}
	}
	day := anchor.AddDate(0, 0, -3).Format("2006-01-02")
	for _, t := range []Transaction{
		{"tx-3001", "cli-101", day, "North Market", "Compra online internacional", 35700, "settled"},
		{"tx-4001", "cli-102", day, "Viação Aérea", "Passagem aérea", 73500, "settled"},
		{"tx-5001", "cli-103", day, "Mercado Central", "Compra de mercado", 12400, "settled"},
	} {
		data, _ := json.Marshal(t)
		if _, err := tx.Exec("INSERT INTO transactions(id,client_id,data) VALUES(?,?,?)", t.ID, t.ClientID, string(data)); err != nil {
			return err
		}
	}
	_, err := tx.Exec("INSERT INTO schema_version(version) VALUES(3)")
	return err
}

package main

import "database/sql"

// Version 7 keeps Beatriz's original card-change request and frees the other
// clients for the chat demo. Only untouched seed rows can be removed.
func (s *Store) migrateSingleSeedCardChange(tx *sql.Tx) error {
	var count int
	if err := tx.QueryRow("SELECT count(*) FROM schema_version WHERE version=7").Scan(&count); err != nil {
		return err
	}
	if count != 0 {
		return nil
	}
	seeds := []struct {
		id, clientID, status, currentCardID, targetCardID, description string
	}{
		{"req-1002", "cli-001", "under_review", "essencial", "viajante-milhas", "Solicitação de troca do Essencial para Viajante Milhas; avaliação pendente"},
		{"req-2002", "cli-002", "open", "essencial", "cotidiano-cashback", "Solicitação de troca do Essencial para Cotidiano Cashback; avaliação pendente"},
		{"req-4002", "cli-102", "open", "cotidiano-cashback", "viajante-milhas", "Solicitação de troca do Cotidiano Cashback para Viajante Milhas; avaliação pendente"},
	}
	for _, seed := range seeds {
		if _, err := tx.Exec(`DELETE FROM service_requests
			WHERE id=? AND client_id=? AND status=?
			  AND json_extract(data,'$.type')='card_change'
			  AND json_extract(data,'$.current_card_id')=?
			  AND json_extract(data,'$.requested_card_id')=?
			  AND json_extract(data,'$.description')=?
			  AND NOT EXISTS (SELECT 1 FROM card_change_operations WHERE request_id=?)`,
			seed.id, seed.clientID, seed.status, seed.currentCardID, seed.targetCardID, seed.description, seed.id); err != nil {
			return err
		}
	}
	_, err := tx.Exec("INSERT INTO schema_version(version) VALUES(7)")
	return err
}

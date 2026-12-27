package main

import "database/sql"

// Version 6 frees the original Fernanda card-change example for the chat demo.
// It never removes a request created through the write flow.
func (s *Store) migrateDemoCardChange(tx *sql.Tx) error {
	var count int
	if err := tx.QueryRow("SELECT count(*) FROM schema_version WHERE version=6").Scan(&count); err != nil {
		return err
	}
	if count != 0 {
		return nil
	}
	if _, err := tx.Exec(`DELETE FROM service_requests
        WHERE id='req-3002' AND client_id='cli-101' AND status='under_review'
          AND json_extract(data,'$.type')='card_change'
          AND json_extract(data,'$.current_card_id')='essencial'
          AND json_extract(data,'$.requested_card_id')='global-cashback'
          AND json_extract(data,'$.description')='Solicitação de troca do Essencial para Global Cashback; avaliação pendente'
          AND NOT EXISTS (SELECT 1 FROM card_change_operations WHERE request_id='req-3002')`); err != nil {
		return err
	}
	_, err := tx.Exec("INSERT INTO schema_version(version) VALUES(6)")
	return err
}

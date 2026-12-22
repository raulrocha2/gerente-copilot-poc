package main

import (
	"database/sql"
	"encoding/json"
	"fmt"
	"time"
)

type CustomerProtocol struct {
	ID              string `json:"id"`
	ClientID        string `json:"client_id"`
	Type            string `json:"type"`
	Status          string `json:"status"`
	Description     string `json:"description"`
	CreatedAt       string `json:"created_at"`
	TransactionID   string `json:"transaction_id,omitempty"`
	CurrentCardID   string `json:"current_card_id,omitempty"`
	RequestedCardID string `json:"requested_card_id,omitempty"`
}

// Version 4 adds customer requests separately from purchase disputes. Existing
// cases and transactions keep their identifiers and status.
func (s *Store) migrateCustomerProtocols(tx *sql.Tx) error {
	if _, err := tx.Exec(`CREATE TABLE IF NOT EXISTS service_requests(
		id TEXT PRIMARY KEY,
		client_id TEXT NOT NULL REFERENCES clients(id),
		status TEXT NOT NULL,
		data TEXT NOT NULL
	);
	CREATE INDEX IF NOT EXISTS service_requests_client ON service_requests(client_id);`); err != nil {
		return err
	}
	var version int
	if err := tx.QueryRow("SELECT count(*) FROM schema_version WHERE version=4").Scan(&version); err != nil {
		return err
	}
	if version != 0 {
		return nil
	}

	anchor := s.now().In(brazil())
	day := func(daysAgo int) string { return anchor.AddDate(0, 0, -daysAgo).Format("2006-01-02") }
	stamp := func(daysAgo int) string { return anchor.AddDate(0, 0, -daysAgo).UTC().Format(time.RFC3339) }
	type disputeSeed struct {
		tx     Transaction
		reason string
		status string
		age    int
	}
	disputes := []disputeSeed{
		{Transaction{"tx-1101", "cli-001", day(12), "Loja Aurora Online", "Pedido não entregue", 18490, "settled"}, "Pedido não entregue após confirmação da compra", "open", 10},
		{Transaction{"tx-1102", "cli-001", day(18), "Assinatura Digital", "Cobrança de assinatura", 3990, "settled"}, "Cobrança após solicitação de cancelamento da assinatura", "under_review", 15},
		{Transaction{"tx-2101", "cli-002", day(9), "Posto Avenida", "Abastecimento", 18500, "settled"}, "Possível cobrança duplicada no abastecimento", "open", 8},
		{Transaction{"tx-2102", "cli-002", day(17), "Loja Centro", "Compra presencial", 27990, "settled"}, "Cliente não reconhece a compra presencial", "under_review", 14},
		{Transaction{"tx-3101", "cli-101", day(7), "North Market", "Compra online internacional", 15900, "settled"}, "Cliente não reconhece a compra internacional", "open", 6},
		{Transaction{"tx-3102", "cli-101", day(14), "Mercado Bairro", "Compra de mercado", 7900, "settled"}, "Possível cobrança duplicada na compra de mercado", "under_review", 12},
		{Transaction{"tx-4101", "cli-102", day(11), "Hotel Central", "Reserva de hospedagem", 148000, "settled"}, "Reserva cancelada sem estorno identificado", "open", 9},
		{Transaction{"tx-4102", "cli-102", day(16), "Viação Aérea", "Passagem aérea", 82000, "settled"}, "Cobrança de passagem não emitida", "under_review", 13},
		{Transaction{"tx-5101", "cli-103", day(8), "Farmácia Central", "Compra em farmácia", 6400, "settled"}, "Possível cobrança duplicada na farmácia", "open", 7},
		{Transaction{"tx-5102", "cli-103", day(19), "Loja Jardim", "Compra online", 12900, "settled"}, "Cliente não reconhece a compra online", "under_review", 16},
	}
	for _, seed := range disputes {
		data, _ := json.Marshal(seed.tx)
		if _, err := tx.Exec("INSERT INTO transactions(id,client_id,data) VALUES(?,?,?)", seed.tx.ID, seed.tx.ClientID, string(data)); err != nil {
			return err
		}
		caseID := fmt.Sprintf("case-%s", seed.tx.ID[3:])
		if err := insertCase(tx, DisputeCase{caseID, seed.tx.ClientID, seed.tx.ID, seed.reason, seed.status, stamp(seed.age)}); err != nil {
			return err
		}
	}

	requests := []CustomerProtocol{
		{"req-1001", "cli-001", "card_reissue", "open", "Segunda via solicitada após perda do cartão; emissão em análise", stamp(4), "", "essencial", ""},
		{"req-1002", "cli-001", "card_change", "under_review", "Solicitação de troca do Essencial para Viajante Milhas; avaliação pendente", stamp(3), "", "essencial", "viajante-milhas"},
		{"req-2001", "cli-002", "card_reissue", "under_review", "Segunda via solicitada por desgaste do cartão; emissão em análise", stamp(5), "", "essencial", ""},
		{"req-2002", "cli-002", "card_change", "open", "Solicitação de troca do Essencial para Cotidiano Cashback; avaliação pendente", stamp(2), "", "essencial", "cotidiano-cashback"},
		{"req-3001", "cli-101", "card_reissue", "open", "Segunda via solicitada após perda do cartão; emissão em análise", stamp(6), "", "essencial", ""},
		{"req-3002", "cli-101", "card_change", "under_review", "Solicitação de troca do Essencial para Global Cashback; avaliação pendente", stamp(2), "", "essencial", "global-cashback"},
		{"req-4001", "cli-102", "card_reissue", "under_review", "Segunda via solicitada por cartão danificado; emissão em análise", stamp(4), "", "cotidiano-cashback", ""},
		{"req-4002", "cli-102", "card_change", "open", "Solicitação de troca do Cotidiano Cashback para Viajante Milhas; avaliação pendente", stamp(1), "", "cotidiano-cashback", "viajante-milhas"},
		{"req-5001", "cli-103", "card_reissue", "open", "Segunda via solicitada por cartão danificado; emissão em análise", stamp(5), "", "essencial", ""},
		{"req-5002", "cli-103", "card_change", "under_review", "Solicitação de troca do Essencial para Cotidiano Cashback; avaliação pendente", stamp(3), "", "essencial", "cotidiano-cashback"},
	}
	for _, request := range requests {
		data, _ := json.Marshal(request)
		if _, err := tx.Exec("INSERT INTO service_requests(id,client_id,status,data) VALUES(?,?,?,?)", request.ID, request.ClientID, request.Status, string(data)); err != nil {
			return err
		}
	}
	_, err := tx.Exec("INSERT INTO schema_version(version) VALUES(4)")
	return err
}

func (s *Store) ListCustomerProtocols(clientID string, page ...int) ([]CustomerProtocol, error) {
	if _, err := s.GetClient(clientID); err != nil {
		return nil, err
	}
	limit, offset := 50, 0
	if len(page) > 0 {
		limit = page[0]
	}
	if len(page) > 1 {
		offset = page[1]
	}
	if limit < 1 || limit > 100 || offset < 0 || offset > 10000 {
		return nil, fmt.Errorf("paginação inválida")
	}
	rows, err := s.db.Query(`SELECT data FROM (
 SELECT json_object('id',id,'client_id',client_id,'type','purchase_dispute','status',status,
 'description',json_extract(data,'$.reason'),'created_at',json_extract(data,'$.created_at'),
 'transaction_id',transaction_id) AS data FROM cases WHERE client_id=?
 UNION ALL SELECT data FROM service_requests WHERE client_id=?
 ) ORDER BY CASE WHEN json_extract(data,'$.status') IN ('open','under_review') THEN 0 ELSE 1 END,
 json_extract(data,'$.created_at') DESC, json_extract(data,'$.id') DESC LIMIT ? OFFSET ?`, clientID, clientID, limit, offset)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	protocols := []CustomerProtocol{}
	for rows.Next() {
		var data string
		if err := rows.Scan(&data); err != nil {
			return nil, err
		}
		var p CustomerProtocol
		if err := json.Unmarshal([]byte(data), &p); err != nil {
			return nil, err
		}
		protocols = append(protocols, p)
	}
	return protocols, rows.Err()
}

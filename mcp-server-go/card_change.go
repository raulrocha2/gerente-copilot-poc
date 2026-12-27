package main

import (
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"time"
)

type CardChangeRequest struct {
	ClientID       string `json:"client_id"`
	TargetCardID   string `json:"target_card_id"`
	SessionID      string `json:"session_id"`
	IdempotencyKey string `json:"idempotency_key"`
}
type CardChangeWrite struct {
	CardChangeRequest
	ApprovalToken string `json:"approval_token"`
}

func (s *Store) migrateCardChange(tx *sql.Tx) error {
	_, err := tx.Exec(`CREATE TABLE IF NOT EXISTS card_change_approvals(token_hash TEXT PRIMARY KEY, proposal_hash TEXT NOT NULL, expires INTEGER NOT NULL, used INTEGER NOT NULL DEFAULT 0);
 CREATE TABLE IF NOT EXISTS card_change_operations(key TEXT PRIMARY KEY, proposal_hash TEXT NOT NULL, token_hash TEXT NOT NULL, request_id TEXT NOT NULL REFERENCES service_requests(id));`)
	return err
}
func (s *Store) cardChangeFacts(q queryer, p CardChangeRequest) (CardClient, CardProduct, error) {
	var c CardClient
	c, err := readJSON[CardClient](q.QueryRow("SELECT data FROM card_clients WHERE id=?", p.ClientID))
	if err != nil {
		return c, CardProduct{}, err
	}
	for _, product := range cardProducts {
		if product.ID == p.TargetCardID && product.ID != c.CurrentCardID {
			return c, product, nil
		}
	}
	return c, CardProduct{}, fmt.Errorf("cartão de destino inválido ou igual ao atual")
}
func (s *Store) validateCardChange(p CardChangeRequest) (CardClient, CardProduct, error) {
	if len(p.SessionID) != 64 || len(p.IdempotencyKey) != 32 {
		return CardClient{}, CardProduct{}, fmt.Errorf("solicitação incompleta")
	}
	return s.cardChangeFacts(s.db, p)
}
func (s *Store) ApproveCardChange(p CardChangeRequest) (string, error) {
	if _, _, err := s.validateCardChange(p); err != nil {
		return "", err
	}
	token := opaque()
	_, err := s.db.Exec("INSERT INTO card_change_approvals(token_hash,proposal_hash,expires) VALUES(?,?,?)", digest(token), digest(p), s.now().Add(5*time.Minute).Unix())
	return token, err
}
func (s *Store) OpenCardChange(a CardChangeWrite) (CustomerProtocol, error) {
	if _, _, err := s.validateCardChange(a.CardChangeRequest); err != nil {
		return CustomerProtocol{}, err
	}
	if len(a.ApprovalToken) != 64 {
		return CustomerProtocol{}, fmt.Errorf("aprovação necessária")
	}
	tx, err := s.db.Begin()
	if err != nil {
		return CustomerProtocol{}, err
	}
	defer tx.Rollback()
	ph, th := digest(a.CardChangeRequest), digest(a.ApprovalToken)
	var prev, prevToken, id string
	err = tx.QueryRow("SELECT proposal_hash,token_hash,request_id FROM card_change_operations WHERE key=?", a.IdempotencyKey).Scan(&prev, &prevToken, &id)
	if err == nil {
		if prev != ph || prevToken != th {
			return CustomerProtocol{}, fmt.Errorf("conflito de idempotência")
		}
		return readJSON[CustomerProtocol](tx.QueryRow("SELECT data FROM service_requests WHERE id=? AND client_id=?", id, a.ClientID))
	}
	if !errors.Is(err, sql.ErrNoRows) {
		return CustomerProtocol{}, err
	}
	var approved string
	var expires int64
	var used int
	if err = tx.QueryRow("SELECT proposal_hash,expires,used FROM card_change_approvals WHERE token_hash=?", th).Scan(&approved, &expires, &used); err != nil || approved != ph || used != 0 {
		return CustomerProtocol{}, fmt.Errorf("aprovação inválida")
	}
	if expires <= s.now().Unix() {
		return CustomerProtocol{}, fmt.Errorf("approval_expired")
	}
	var existing string
	err = tx.QueryRow(`SELECT id FROM service_requests WHERE client_id=? AND status IN ('open','under_review') AND json_extract(data,'$.type')='card_change' AND json_extract(data,'$.requested_card_id')=? LIMIT 1`, a.ClientID, a.TargetCardID).Scan(&existing)
	if err == nil {
		return CustomerProtocol{}, fmt.Errorf("solicitação de troca já ativa")
	}
	if !errors.Is(err, sql.ErrNoRows) {
		return CustomerProtocol{}, err
	}
	client, _, err := s.cardChangeFacts(tx, a.CardChangeRequest)
	if err != nil {
		return CustomerProtocol{}, err
	}
	request := CustomerProtocol{ID: "req-" + opaque()[:12], ClientID: a.ClientID, Type: "card_change", Status: "open", Description: "Solicitação de troca de cartão; avaliação pendente", CreatedAt: s.now().UTC().Format(time.RFC3339), CurrentCardID: client.CurrentCardID, RequestedCardID: a.TargetCardID}
	data, _ := json.Marshal(request)
	if _, err = tx.Exec("INSERT INTO service_requests(id,client_id,status,data) VALUES(?,?,?,?)", request.ID, request.ClientID, request.Status, string(data)); err != nil {
		return CustomerProtocol{}, err
	}
	if _, err = tx.Exec("UPDATE card_change_approvals SET used=1 WHERE token_hash=?", th); err != nil {
		return CustomerProtocol{}, err
	}
	if _, err = tx.Exec("INSERT INTO card_change_operations VALUES(?,?,?,?)", a.IdempotencyKey, ph, th, request.ID); err != nil {
		return CustomerProtocol{}, err
	}
	if err = tx.Commit(); err != nil {
		return CustomerProtocol{}, err
	}
	return request, nil
}

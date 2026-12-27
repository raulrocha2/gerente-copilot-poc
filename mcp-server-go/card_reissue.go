package main

import (
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"strings"
	"time"
	"unicode/utf8"
)

type ReissueRequest struct {
	ClientID       string `json:"client_id"`
	Reason         string `json:"reason"`
	SessionID      string `json:"session_id"`
	IdempotencyKey string `json:"idempotency_key"`
}
type ReissueWrite struct {
	ReissueRequest
	ApprovalToken string `json:"approval_token"`
}

func (s *Store) migrateReissue(tx *sql.Tx) error {
	if _, err := tx.Exec(`CREATE TABLE IF NOT EXISTS reissue_approvals(token_hash TEXT PRIMARY KEY, proposal_hash TEXT NOT NULL, expires INTEGER NOT NULL, used INTEGER NOT NULL DEFAULT 0);
 CREATE TABLE IF NOT EXISTS reissue_operations(key TEXT PRIMARY KEY, proposal_hash TEXT NOT NULL, token_hash TEXT NOT NULL, request_id TEXT NOT NULL REFERENCES service_requests(id));`); err != nil {
		return err
	}
	var count int
	if err := tx.QueryRow("SELECT count(*) FROM schema_version WHERE version=5").Scan(&count); err != nil {
		return err
	}
	if count != 0 {
		return nil
	}
	// Remove only untouched seeded examples. Existing cases, card changes and new requests remain intact.
	if _, err := tx.Exec(`DELETE FROM service_requests WHERE (id='req-3001' AND client_id='cli-101' AND status='open' AND json_extract(data,'$.description')='Segunda via solicitada após perda do cartão; emissão em análise') OR (id='req-5001' AND client_id='cli-103' AND status='open' AND json_extract(data,'$.description')='Segunda via solicitada por cartão danificado; emissão em análise')`); err != nil {
		return err
	}
	_, err := tx.Exec("INSERT INTO schema_version(version) VALUES(5)")
	return err
}
func (s *Store) validateReissue(p ReissueRequest) (CardClient, error) {
	if len(p.SessionID) != 64 || len(p.IdempotencyKey) != 32 || p.Reason != strings.TrimSpace(p.Reason) || utf8.RuneCountInString(p.Reason) < 3 || utf8.RuneCountInString(p.Reason) > 280 {
		return CardClient{}, fmt.Errorf("solicitação incompleta")
	}
	return readJSON[CardClient](s.db.QueryRow("SELECT data FROM card_clients WHERE id=?", p.ClientID))
}
func (s *Store) ApproveReissue(p ReissueRequest) (string, error) {
	if _, err := s.validateReissue(p); err != nil {
		return "", err
	}
	token := opaque()
	_, err := s.db.Exec("INSERT INTO reissue_approvals(token_hash,proposal_hash,expires) VALUES(?,?,?)", digest(token), digest(p), s.now().Add(5*time.Minute).Unix())
	return token, err
}
func (s *Store) OpenReissue(a ReissueWrite) (CustomerProtocol, error) {
	if _, err := s.validateReissue(a.ReissueRequest); err != nil {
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
	ph, th := digest(a.ReissueRequest), digest(a.ApprovalToken)
	var prev, prevToken, id string
	err = tx.QueryRow("SELECT proposal_hash,token_hash,request_id FROM reissue_operations WHERE key=?", a.IdempotencyKey).Scan(&prev, &prevToken, &id)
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
	if err = tx.QueryRow("SELECT proposal_hash,expires,used FROM reissue_approvals WHERE token_hash=?", th).Scan(&approved, &expires, &used); err != nil || approved != ph || used != 0 {
		return CustomerProtocol{}, fmt.Errorf("aprovação inválida")
	}
	if expires <= s.now().Unix() {
		return CustomerProtocol{}, fmt.Errorf("approval_expired")
	}
	var existing string
	err = tx.QueryRow(`SELECT id FROM service_requests WHERE client_id=? AND status IN ('open','under_review') AND json_extract(data,'$.type')='card_reissue' LIMIT 1`, a.ClientID).Scan(&existing)
	if err == nil {
		return CustomerProtocol{}, fmt.Errorf("segunda via já solicitada")
	}
	if !errors.Is(err, sql.ErrNoRows) {
		return CustomerProtocol{}, err
	}
	card, err := readJSON[CardClient](tx.QueryRow("SELECT data FROM card_clients WHERE id=?", a.ClientID))
	if err != nil {
		return CustomerProtocol{}, err
	}
	request := CustomerProtocol{ID: "req-" + opaque()[:12], ClientID: a.ClientID, Type: "card_reissue", Status: "open", Description: a.Reason, CreatedAt: s.now().UTC().Format(time.RFC3339), CurrentCardID: card.CurrentCardID}
	data, _ := json.Marshal(request)
	if _, err = tx.Exec("INSERT INTO service_requests(id,client_id,status,data) VALUES(?,?,?,?)", request.ID, request.ClientID, request.Status, string(data)); err != nil {
		return CustomerProtocol{}, err
	}
	if _, err = tx.Exec("UPDATE reissue_approvals SET used=1 WHERE token_hash=?", th); err != nil {
		return CustomerProtocol{}, err
	}
	if _, err = tx.Exec("INSERT INTO reissue_operations VALUES(?,?,?,?)", a.IdempotencyKey, ph, th, request.ID); err != nil {
		return CustomerProtocol{}, err
	}
	if err = tx.Commit(); err != nil {
		return CustomerProtocol{}, err
	}
	return request, nil
}

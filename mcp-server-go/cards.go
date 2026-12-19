package main

import (
	"database/sql"
	"encoding/json"
	"fmt"
	"sort"
	"time"
)

type CardClient struct {
	ID            string `json:"id"`
	Name          string `json:"name"`
	CurrentCardID string `json:"current_card_id"`
}

type CardEvent struct {
	ID          string `json:"id"`
	ClientID    string `json:"client_id"`
	Date        string `json:"date"`
	Merchant    string `json:"merchant"`
	Category    string `json:"category"`
	Country     string `json:"country"`
	AmountCents int64  `json:"amount_cents"`
	Status      string `json:"status"`
}

type CardProduct struct {
	ID             string `json:"id"`
	Name           string `json:"name"`
	Kind           string `json:"kind"`
	AnnualFeeCents int64  `json:"annual_fee_cents"`
	Benefit        string `json:"benefit"`
}

type SpendBucket struct {
	Key         string `json:"key"`
	AmountCents int64  `json:"amount_cents"`
	Count       int    `json:"count"`
}

type CardProfile struct {
	Client                  CardClient    `json:"client"`
	PeriodStart             string        `json:"period_start"`
	PeriodEnd               string        `json:"period_end"`
	SettledCount            int           `json:"settled_count"`
	TotalSpendCents         int64         `json:"total_spend_cents"`
	InternationalSpendCents int64         `json:"international_spend_cents"`
	TravelSpendCents        int64         `json:"travel_spend_cents"`
	Monthly                 []SpendBucket `json:"monthly"`
	Categories              []SpendBucket `json:"categories"`
	Events                  []CardEvent   `json:"-"`
}

type CardScore struct {
	Product          CardProduct `json:"product"`
	CashbackCents    int64       `json:"cashback_cents"`
	Points           int64       `json:"points"`
	PointsValueCents int64       `json:"points_value_cents"`
	NetBenefitCents  int64       `json:"net_benefit_cents"`
}

type CardRanking struct {
	Profile                CardProfile `json:"profile"`
	Cards                  []CardScore `json:"cards"`
	CurrentCardID          string      `json:"current_card_id"`
	CurrentNetBenefitCents int64       `json:"current_net_benefit_cents"`
	EstimatedGainCents     int64       `json:"estimated_gain_cents"`
	RecommendedID          string      `json:"recommended_id"`
}

var cardClients = []CardClient{
	{"cli-101", "Fernanda Lima", "essencial"},
	{"cli-102", "Ricardo Nogueira", "cotidiano-cashback"},
	{"cli-103", "Beatriz Oliveira", "essencial"},
}

var cardProducts = []CardProduct{
	{"global-cashback", "Global Cashback", "cashback", 36000, "3% em compras internacionais e 0,5% em compras nacionais"},
	{"viajante-milhas", "Viajante Milhas", "miles", 48000, "2 pontos por real em viagens e 1 ponto por real nas demais compras"},
	{"cotidiano-cashback", "Cotidiano Cashback", "cashback", 18000, "1,2% em compras nacionais e 0,4% em compras internacionais"},
	{"essencial", "Essencial", "cashback", 0, "0,3% em todas as compras, sem anuidade"},
}

func (s *Store) migrateCards(tx *sql.Tx) error {
	if _, err := tx.Exec(`CREATE TABLE IF NOT EXISTS card_clients(id TEXT PRIMARY KEY, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS card_events(id TEXT PRIMARY KEY, client_id TEXT NOT NULL REFERENCES card_clients(id), date TEXT NOT NULL, category TEXT NOT NULL, status TEXT NOT NULL, data TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS card_events_client_date ON card_events(client_id,date DESC,id DESC);`); err != nil {
		return err
	}
	var version int
	if err := tx.QueryRow("SELECT count(*) FROM schema_version WHERE version=2").Scan(&version); err != nil {
		return err
	}
	if version != 0 {
		return nil
	}
	for _, c := range cardClients {
		data, _ := json.Marshal(c)
		if _, err := tx.Exec("INSERT INTO card_clients(id,data) VALUES(?,?)", c.ID, string(data)); err != nil {
			return err
		}
	}
	anchor := s.now().In(brazil())
	for _, client := range cardClients {
		for monthOffset := 11; monthOffset >= 0; monthOffset-- {
			month := anchor.AddDate(0, -monthOffset, 0)
			for n := 0; n < 12; n++ {
				event := cardEventFor(client.ID, month, n)
				if monthOffset == 0 && n+1 > anchor.Day() {
					event.Date = fmt.Sprintf("%04d-%02d-%02d", month.Year(), month.Month(), anchor.Day())
				}
				data, _ := json.Marshal(event)
				if _, err := tx.Exec("INSERT INTO card_events(id,client_id,date,category,status,data) VALUES(?,?,?,?,?,?)", event.ID, event.ClientID, event.Date, event.Category, event.Status, string(data)); err != nil {
					return err
				}
			}
		}
	}
	// Existing IDs and case links remain stable while display names are refreshed.
	clientNames := map[string]struct{ name, segment string }{
		"cli-001": {"Mariana Costa", "Personnalité"},
		"cli-002": {"Carlos Almeida", "Varejo"},
	}
	for id, v := range clientNames {
		if _, err := tx.Exec("UPDATE clients SET data=json_set(data,'$.name',?,'$.segment',?) WHERE id=?", v.name, v.segment, id); err != nil {
			return err
		}
	}
	merchants := map[string]string{
		"tx-1001": "Loja Aurora Online", "tx-1002": "Loja Aurora Online",
		"tx-1004": "Marketplace Central", "tx-1005": "Companhia Aérea Atlântica",
		"tx-1006": "Loja Horizonte", "tx-2001": "Mercado Central",
	}
	for id, merchant := range merchants {
		if _, err := tx.Exec("UPDATE transactions SET data=json_set(data,'$.merchant',?) WHERE id=?", merchant, id); err != nil {
			return err
		}
	}
	_, err := tx.Exec("INSERT INTO schema_version(version) VALUES(2)")
	return err
}

func cardEventFor(clientID string, month time.Time, n int) CardEvent {
	e := CardEvent{ID: fmt.Sprintf("sp-%s-%04d%02d-%02d", clientID, month.Year(), month.Month(), n+1), ClientID: clientID,
		Date: fmt.Sprintf("%04d-%02d-%02d", month.Year(), month.Month(), n+1), Status: "settled", Country: "BR"}
	switch clientID {
	case "cli-101":
		if n < 8 {
			e.Category, e.Country, e.Merchant, e.AmountCents = "online", "US", "North Market", int64(23000+n*1900)
		} else {
			e.Category, e.Merchant, e.AmountCents = "everyday", "Mercado Central", int64(11000+n*500)
		}
	case "cli-102":
		if n < 6 {
			e.Category, e.Merchant, e.AmountCents = "flight", "Viação Aérea", int64(56000+n*3500)
		} else if n < 8 {
			e.Category, e.Country, e.Merchant, e.AmountCents = "hotel", "US", "Hotel Central", int64(82000+n*3000)
		} else {
			e.Category, e.Merchant, e.AmountCents = "everyday", "Mercado Central", int64(9000+n*600)
		}
	case "cli-103":
		e.Category, e.Merchant, e.AmountCents = "everyday", "Mercado Central", int64(6500+n*500)
	case "cli-001":
		if n < 7 {
			e.Category, e.Merchant, e.AmountCents = "online", "Loja Aurora Online", int64(14000+n*1300)
		} else {
			e.Category, e.Merchant, e.AmountCents = "everyday", "Mercado Central", int64(9000+n*500)
		}
	case "cli-002":
		e.Category, e.Merchant, e.AmountCents = "everyday", "Mercado Central", int64(7000+n*450)
	}
	if n == 10 && month.Month()%3 == 0 {
		e.Status = "refunded"
	}
	if n == 11 && month.Month()%4 == 0 {
		e.Status = "pending"
	}
	return e
}

func (s *Store) ListCardClients() ([]CardClient, error) {
	rows, err := s.db.Query("SELECT data FROM card_clients ORDER BY id")
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	clients := []CardClient{}
	for rows.Next() {
		var data string
		if err := rows.Scan(&data); err != nil {
			return nil, err
		}
		var c CardClient
		if err := json.Unmarshal([]byte(data), &c); err != nil {
			return nil, err
		}
		clients = append(clients, c)
	}
	return clients, rows.Err()
}

func (s *Store) ListCardEvents(clientID string, limit, offset int, category, month string) (map[string]any, error) {
	if limit < 1 || limit > 50 || offset < 0 || offset > 10000 {
		return nil, fmt.Errorf("paginação inválida")
	}
	if _, err := readJSON[CardClient](s.db.QueryRow("SELECT data FROM card_clients WHERE id=?", clientID)); err != nil {
		return nil, err
	}
	if category != "" && category != "online" && category != "flight" && category != "hotel" && category != "everyday" {
		return nil, fmt.Errorf("categoria inválida")
	}
	if month != "" {
		if _, err := time.Parse("2006-01", month); err != nil {
			return nil, fmt.Errorf("mês inválido")
		}
	}
	var total int
	where := " WHERE client_id=? AND (?='' OR category=?) AND (?='' OR substr(date,1,7)=?)"
	args := []any{clientID, category, category, month, month}
	if err := s.db.QueryRow("SELECT count(*) FROM card_events"+where, args...).Scan(&total); err != nil {
		return nil, err
	}
	rows, err := s.db.Query("SELECT data FROM card_events"+where+" ORDER BY date DESC,id DESC LIMIT ? OFFSET ?", append(args, limit, offset)...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	events := []CardEvent{}
	for rows.Next() {
		var data string
		if err := rows.Scan(&data); err != nil {
			return nil, err
		}
		var e CardEvent
		if err := json.Unmarshal([]byte(data), &e); err != nil {
			return nil, err
		}
		events = append(events, e)
	}
	return map[string]any{"events": events, "total": total, "limit": limit, "offset": offset}, rows.Err()
}

func (s *Store) CardSpendingProfile(clientID string) (CardProfile, error) {
	client, err := readJSON[CardClient](s.db.QueryRow("SELECT data FROM card_clients WHERE id=?", clientID))
	if err != nil {
		return CardProfile{}, err
	}
	rows, err := s.db.Query("SELECT data FROM card_events WHERE client_id=? ORDER BY date,id", clientID)
	if err != nil {
		return CardProfile{}, err
	}
	defer rows.Close()
	p := CardProfile{Client: client, Monthly: []SpendBucket{}, Categories: []SpendBucket{}, Events: []CardEvent{}}
	months := map[string]*SpendBucket{}
	categories := map[string]*SpendBucket{}
	for rows.Next() {
		var data string
		if err := rows.Scan(&data); err != nil {
			return p, err
		}
		var e CardEvent
		if err := json.Unmarshal([]byte(data), &e); err != nil {
			return p, err
		}
		if p.PeriodStart == "" || e.Date < p.PeriodStart {
			p.PeriodStart = e.Date
		}
		if e.Date > p.PeriodEnd {
			p.PeriodEnd = e.Date
		}
		if e.Status != "settled" {
			continue
		}
		p.Events = append(p.Events, e)
		p.SettledCount++
		p.TotalSpendCents += e.AmountCents
		if e.Country != "BR" {
			p.InternationalSpendCents += e.AmountCents
		}
		if e.Category == "flight" || e.Category == "hotel" {
			p.TravelSpendCents += e.AmountCents
		}
		key := e.Date[:7]
		if months[key] == nil {
			months[key] = &SpendBucket{Key: key}
		}
		months[key].AmountCents += e.AmountCents
		months[key].Count++
		if categories[e.Category] == nil {
			categories[e.Category] = &SpendBucket{Key: e.Category}
		}
		categories[e.Category].AmountCents += e.AmountCents
		categories[e.Category].Count++
	}
	if err := rows.Err(); err != nil {
		return p, err
	}
	for _, b := range months {
		p.Monthly = append(p.Monthly, *b)
	}
	for _, b := range categories {
		p.Categories = append(p.Categories, *b)
	}
	sort.Slice(p.Monthly, func(i, j int) bool { return p.Monthly[i].Key < p.Monthly[j].Key })
	sort.Slice(p.Categories, func(i, j int) bool { return p.Categories[i].AmountCents > p.Categories[j].AmountCents })
	return p, nil
}

func (s *Store) RankCards(clientID string) (CardRanking, error) {
	p, err := s.CardSpendingProfile(clientID)
	if err != nil {
		return CardRanking{}, err
	}
	r := CardRanking{Profile: p, Cards: []CardScore{}, CurrentCardID: p.Client.CurrentCardID}
	for _, product := range cardProducts {
		score := CardScore{Product: product}
		for _, e := range p.Events {
			switch product.ID {
			case "global-cashback":
				if e.Country != "BR" {
					score.CashbackCents += e.AmountCents * 3 / 100
				} else {
					score.CashbackCents += e.AmountCents * 5 / 1000
				}
			case "viajante-milhas":
				if e.Category == "flight" || e.Category == "hotel" {
					score.Points += e.AmountCents * 2 / 100
				} else {
					score.Points += e.AmountCents / 100
				}
			case "cotidiano-cashback":
				if e.Country == "BR" {
					score.CashbackCents += e.AmountCents * 12 / 1000
				} else {
					score.CashbackCents += e.AmountCents * 4 / 1000
				}
			case "essencial":
				score.CashbackCents += e.AmountCents * 3 / 1000
			}
		}
		score.PointsValueCents = score.Points // One point is valued at one cent.
		score.NetBenefitCents = score.CashbackCents + score.PointsValueCents - product.AnnualFeeCents
		r.Cards = append(r.Cards, score)
	}
	sort.Slice(r.Cards, func(i, j int) bool {
		a, b := r.Cards[i], r.Cards[j]
		if a.NetBenefitCents != b.NetBenefitCents {
			return a.NetBenefitCents > b.NetBenefitCents
		}
		if a.Product.AnnualFeeCents != b.Product.AnnualFeeCents {
			return a.Product.AnnualFeeCents < b.Product.AnnualFeeCents
		}
		return a.Product.ID < b.Product.ID
	})
	currentFound := false
	for _, score := range r.Cards {
		if score.Product.ID == r.CurrentCardID {
			r.CurrentNetBenefitCents = score.NetBenefitCents
			currentFound = true
			break
		}
	}
	if !currentFound {
		return CardRanking{}, fmt.Errorf("cartão atual fora do catálogo")
	}
	if p.SettledCount > 0 {
		for _, score := range r.Cards {
			if score.NetBenefitCents > 0 {
				if score.NetBenefitCents > r.CurrentNetBenefitCents {
					r.RecommendedID = score.Product.ID
					r.EstimatedGainCents = score.NetBenefitCents - r.CurrentNetBenefitCents
				} else {
					r.RecommendedID = r.CurrentCardID
				}
				break
			}
		}
	}
	r.Profile.Events = nil
	return r, nil
}

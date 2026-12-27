import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fastapi.testclient import TestClient
from agent import Agent
from config import Settings
from web import create_app
from llm import LLMConfigurationError
from telemetry import telemetry


class WebTests(unittest.TestCase):
    def setUp(self):
        self.agent = AsyncMock()
        self.client = TestClient(create_app(Settings(), self.agent))
        self.client.__enter__()
        boot = self.client.get('/api/bootstrap').json()
        self.headers = {'Origin': 'http://testserver', 'X-CSRF-Token': boot['csrf']}
        self.body = {'client_id': 'cli-001', 'transaction_id': 'tx-1002', 'reason': 'Duplicidade'}

    def tearDown(self):
        self.client.__exit__(None, None, None)

    def test_csrf_and_origin(self):
        self.assertEqual(self.client.post('/api/prepare', json=self.body).status_code, 403)
        self.assertEqual(self.client.post('/api/prepare', json=self.body, headers={**self.headers, 'Origin': 'https://evil.example'}).status_code, 403)
        self.agent.prepare.assert_not_awaited()

    def test_invalid_input_and_extra_fields(self):
        for body in ({**self.body, 'reason': 'x'}, {**self.body, 'confirmed': True}):
            self.assertEqual(self.client.post('/api/prepare', json=body, headers=self.headers).status_code, 422)
        self.agent.prepare.assert_not_awaited()

    def test_session_binding(self):
        p = {'operation_id': 'a'*32, 'state': 'WAIT_CONFIRMATION', 'context': {}, 'briefing': {}, 'case': None,
             'proposal': {'session_id': self.client.cookies.get('copilot_session')}}
        self.agent.prepare.return_value = p
        self.assertEqual(self.client.post('/api/prepare', json=self.body, headers=self.headers).status_code, 200)
        self.client.cookies.clear()
        csrf = self.client.get('/api/bootstrap').json()['csrf']
        r = self.client.post('/api/confirm', json={'operation_id': 'a'*32}, headers={**self.headers, 'X-CSRF-Token': csrf})
        self.assertEqual(r.status_code, 404)
        self.agent.confirm.assert_not_awaited()

    def test_cookie_and_headers(self):
        response = self.client.get('/api/bootstrap')
        self.assertIn('HttpOnly', response.headers['set-cookie'])
        self.assertIn('SameSite=strict', response.headers['set-cookie'])
        self.assertIn("frame-ancestors 'none'", response.headers['content-security-policy'])

    def test_body_limit(self):
        r = self.client.post('/api/prepare', content='x'*5000, headers=self.headers)
        self.assertEqual(r.status_code, 413)

    def test_card_recommendation_requires_valid_session_and_client(self):
        body = {'client_id': 'cli-101'}
        self.assertEqual(self.client.post('/api/card-recommendations', json=body).status_code, 403)
        self.assertEqual(self.client.post('/api/card-recommendations', json={**body, 'preference':'cashback'}, headers=self.headers).status_code, 422)
        self.assertEqual(self.client.post('/api/card-recommendations', json={'client_id':'invalid'}, headers=self.headers).status_code, 422)
        self.agent.recommend_card.return_value = {'ranking': {}, 'briefing': {}}
        self.assertEqual(self.client.post('/api/card-recommendations', json=body, headers=self.headers).status_code, 200)
        self.agent.recommend_card.assert_awaited_once_with('cli-101')

    def test_chat_is_separate_by_client_and_session_and_can_be_cleared(self):
        self.agent.chat_reply.return_value = {'answer':'O cartão atual é Essencial.', 'sources':['cards']}
        url = '/api/chat/cli-101/messages'
        self.assertEqual(self.client.post(url, json={'question':'Qual é o cartão atual?'}).status_code, 403)
        self.assertEqual(self.client.post(url, json={'question':'x'}, headers=self.headers).status_code, 422)
        sent = self.client.post(url, json={'question':'Qual é o cartão atual?'}, headers=self.headers)
        self.assertEqual(sent.status_code, 200)
        self.assertEqual(len(self.client.get('/api/chat/cli-101').json()['messages']), 1)
        self.assertEqual(self.client.get('/api/chat/cli-102').json()['messages'], [])
        self.client.cookies.clear()
        new_csrf = self.client.get('/api/bootstrap').json()['csrf']
        self.assertEqual(self.client.get('/api/chat/cli-101').json()['messages'], [])
        self.assertEqual(self.client.delete('/api/chat/cli-101', headers={'Origin':'http://testserver','X-CSRF-Token':new_csrf}).status_code, 200)

    def test_chat_keeps_only_eight_successful_turns(self):
        self.agent.chat_reply.return_value = {'answer':'Resposta.', 'sources':['cards']}
        for n in range(9):
            response = self.client.post('/api/chat/cli-101/messages', json={'question':f'Pergunta {n}'}, headers=self.headers)
            self.assertEqual(response.status_code, 200)
        messages = self.client.get('/api/chat/cli-101').json()['messages']
        self.assertEqual(len(messages), 8)
        self.assertEqual(messages[0]['question'], 'Pergunta 1')

    def test_chat_failure_does_not_enter_memory(self):
        self.agent.chat_reply.side_effect = LLMConfigurationError('Chat indisponível')
        response = self.client.post('/api/chat/cli-101/messages', json={'question':'Qual cartão atual?'}, headers=self.headers)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.client.get('/api/chat/cli-101').json()['messages'], [])

    def test_observability_records_metadata_only_and_filters(self):
        telemetry.items.clear()
        self.agent.chat_reply.return_value = {'answer':'O cartão atual é Essencial.', 'sources':['cards']}
        question = 'Qual é o cartão atual do cliente?'
        sent = self.client.post('/api/chat/cli-101/messages', json={'question':question}, headers=self.headers)
        self.assertEqual(sent.status_code, 200)
        rows = self.client.get('/api/observability/executions?flow=chat').json()
        self.assertEqual(rows['total'], 1)
        self.assertEqual(rows['items'][0]['status'], 'success')
        detail = self.client.get('/api/observability/executions/' + rows['items'][0]['id']).json()
        self.assertEqual(detail['flow'], 'chat')
        self.assertNotIn(question, str(detail))
        self.assertNotIn('cli-101', str(detail))
        self.assertEqual(self.client.get('/api/observability/summary').json()['flows']['chat']['count'], 1)
        self.assertEqual(self.client.get('/api/observability/executions?flow=chat').json()['total'], 1)

    def test_confirm_has_its_own_execution_without_openai(self):
        telemetry.items.clear()
        p = {'operation_id': 'b'*32, 'state': 'WAIT_CONFIRMATION', 'context': {}, 'briefing': {}, 'case': None,
             'proposal': {'session_id': self.client.cookies.get('copilot_session')}}
        self.agent.prepare.return_value = p
        self.assertEqual(self.client.post('/api/prepare', json=self.body, headers=self.headers).status_code, 200)
        self.assertEqual(self.client.post('/api/confirm', json={'operation_id': 'b'*32}, headers=self.headers).status_code, 200)
        rows = self.client.get('/api/observability/executions?flow=dispute_confirm').json()
        self.assertEqual(rows['total'], 1)
        self.assertEqual(rows['items'][0]['status'], 'success')
        self.assertIsNone(rows['items'][0]['input_tokens'])

    def test_rate_limit_rejects_eleventh_recommendation(self):
        self.agent.recommend_card.return_value = {'ranking': {}, 'briefing': {}}
        for _ in range(10):
            self.assertEqual(self.client.post('/api/card-recommendations', json={'client_id':'cli-101'}, headers=self.headers).status_code, 200)
        self.assertEqual(self.client.post('/api/card-recommendations', json={'client_id':'cli-101'}, headers=self.headers).status_code, 429)
        self.assertEqual(self.agent.recommend_card.await_count, 10)

    def test_clear_invalid_chat_is_rejected(self):
        self.assertEqual(self.client.delete('/api/chat/unknown', headers=self.headers).status_code, 422)

    def send_chat(self, question, client='cli-101'):
        return self.client.post(f'/api/chat/{client}/messages', json={'question':question}, headers=self.headers)

    def prepare_chat(self):
        self.agent.chat_reply.return_value = {'answer':'Analisando', 'sources':['transactions'],
            'dispute_action':'prepare', 'transaction_id':'tx-3001', 'dispute_reason':'Não reconheço'}
        self.agent.prepare.return_value = {
            'operation_id':'c'*32, 'state':'WAIT_CONFIRMATION', 'case':None,
            'context':{'client':{'name':'Fernanda'}, 'transaction':{'id':'tx-3001', 'merchant':'Mercado',
                'amount_cents':35700,'date':'2026-12-01'}, 'reason':'Não reconheço',
                'eligibility':{'eligible':True,'reasons':['Compra elegível']}},
            'briefing':{'content':{'resumo':'Pode solicitar análise.', 'fala_sugerida':'Revise e confirme.'}}}
        return self.send_chat('Contestar tx-3001 porque não reconheço')

    def test_chat_analyzes_without_writing_then_confirms_once(self):
        response = self.prepare_chat()
        self.assertEqual(response.status_code, 200)
        self.assertIn('Fala sugerida', response.json()['message']['answer'])
        self.agent.confirm.assert_not_awaited()
        async def confirm(p):
            p['case'] = {'id':'case-123', 'status':'OPEN'}
            p['state'] = 'DONE'
        self.agent.confirm.side_effect = confirm
        for _ in range(2):
            response = self.send_chat('confirmar contestação')
            self.assertEqual(response.status_code, 200)
            self.assertIn('case-123', response.json()['message']['answer'])
        self.agent.confirm.assert_awaited_once()

    def test_confirmation_is_explicit_and_bound_to_client_and_session(self):
        self.prepare_chat()
        self.agent.chat_reply.return_value = {'answer':'Revise os dados.', 'sources':['transactions']}
        self.send_chat('sim')
        self.send_chat('confirmar contestação', 'cli-102')
        self.agent.confirm.assert_not_awaited()
        self.client.cookies.clear()
        self.headers['X-CSRF-Token'] = self.client.get('/api/bootstrap').json()['csrf']
        self.send_chat('confirmar contestação')
        self.agent.confirm.assert_not_awaited()

    def test_cancel_and_clear_discard_pending_analysis(self):
        for clear in (False, True):
            self.prepare_chat()
            if clear:
                self.client.delete('/api/chat/cli-101', headers=self.headers)
            else:
                self.send_chat('cancelar contestação')
            self.send_chat('confirmar contestação')
        self.agent.confirm.assert_not_awaited()

    def test_confirmation_retry_preserves_operation(self):
        self.prepare_chat()
        self.agent.confirm.side_effect = ValueError('Falha temporária')
        self.assertEqual(self.send_chat('confirmar contestação').status_code, 400)
        self.send_chat('confirmar contestação')
        calls = self.agent.confirm.await_args_list
        self.assertIs(calls[0].args[0], calls[1].args[0])

    def test_missing_details_do_not_prepare(self):
        self.agent.chat_reply.return_value = {'answer':'Qual compra?', 'sources':['transactions'], 'dispute_action':'none'}
        self.send_chat('Quero contestar uma compra')
        self.agent.prepare.assert_not_awaited()
        self.agent.confirm.assert_not_awaited()

    def test_card_change_exact_confirmation_requires_pending_request(self):
        response = self.client.post('/api/chat/cli-101/messages',
            json={'question':'confirmar troca de cartão'}, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertIn('Não há troca', response.json()['message']['answer'])
        self.agent.confirm.assert_not_awaited()

    def test_card_change_chat_revises_before_write_and_is_client_bound(self):
        from unittest.mock import patch
        draft = {'proposal': {'client_id':'cli-101', 'target_card_id':'global-cashback'},
                 'current': {'id':'essencial', 'name':'Essencial'},
                 'target': {'id':'global-cashback', 'name':'Global Cashback', 'annual_fee_cents':36000},
                 'expires':float('inf'), 'request':None}
        self.agent.chat_reply.return_value = {'answer':'Vou preparar a troca.', 'sources':['cards'],
            'dispute_action':'card_change', 'target_card_id':'global-cashback'}
        async def register(_, pending):
            pending['request'] = {'id':'req-new', 'status':'open'}
            return pending['request']
        with patch('chat_card_change.prepare', new=AsyncMock(return_value=draft)) as prepare, \
             patch('chat_card_change.confirm', new=AsyncMock(side_effect=register)) as confirm:
            sent = self.send_chat('Quero solicitar a troca para o Global Cashback')
            self.assertEqual(sent.status_code, 200)
            self.assertIn('confirmar troca de cartão', sent.json()['message']['answer'])
            prepare.assert_awaited_once()
            confirm.assert_not_awaited()
            self.send_chat('confirmar troca de cartão', 'cli-102')
            confirm.assert_not_awaited()
            self.send_chat('sim')
            confirm.assert_not_awaited()
            confirmed = self.send_chat('confirmar troca de cartão')
            self.assertEqual(confirmed.status_code, 200)
            self.assertIn('req-new', confirmed.json()['message']['answer'])
            self.assertEqual(confirm.await_count, 1)

    def test_reissue_chat_requires_exact_confirmation_and_is_client_bound(self):
        from unittest.mock import patch
        draft = {'proposal': {'client_id':'cli-101','reason':'Cartão danificado'},
                 'current': {'id':'essencial','name':'Essencial'},
                 'expires':float('inf'), 'request':None}
        self.agent.chat_reply.return_value = {'answer':'Vou preparar a segunda via.', 'sources':['cards'],
            'dispute_action':'card_reissue', 'reissue_reason':'Cartão danificado'}
        async def register(_, pending):
            pending['request']={'id':'req-reissue','status':'open'}
            return pending['request']
        with patch('chat_reissue.prepare', new=AsyncMock(return_value=draft)) as prepare, \
             patch('chat_reissue.confirm', new=AsyncMock(side_effect=register)) as confirm:
            sent=self.send_chat('Quero uma segunda via, meu cartão está danificado')
            self.assertEqual(sent.status_code,200)
            self.assertIn('confirmar segunda via',sent.json()['message']['answer'])
            prepare.assert_awaited_once()
            confirm.assert_not_awaited()
            self.send_chat('confirmar segunda via','cli-102')
            self.send_chat('sim')
            confirm.assert_not_awaited()
            confirmed=self.send_chat('confirmar segunda via')
            self.assertEqual(confirmed.status_code,200)
            self.assertIn('req-reissue',confirmed.json()['message']['answer'])
            confirm.assert_awaited_once()

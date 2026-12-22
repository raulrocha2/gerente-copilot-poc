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

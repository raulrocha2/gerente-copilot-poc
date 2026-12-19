import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fastapi.testclient import TestClient
from agent import Agent
from config import Settings
from web import create_app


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
        self.assertEqual(self.client.post('/api/card-recommendations', json={'client_id':'cli-999'}, headers=self.headers).status_code, 422)
        self.agent.recommend_card.return_value = {'ranking': {}, 'briefing': {}}
        self.assertEqual(self.client.post('/api/card-recommendations', json=body, headers=self.headers).status_code, 200)
        self.agent.recommend_card.assert_awaited_once_with('cli-101')

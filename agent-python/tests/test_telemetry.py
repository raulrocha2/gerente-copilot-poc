import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from telemetry import Telemetry


class TelemetryTests(unittest.TestCase):
    def test_bounded_history_filters_and_token_availability(self):
        store = Telemetry(limit=2)
        old = store.begin('chat')
        store.finish(old, 'success')
        fallback = store.begin('recommendation')
        store.step(fallback, 'openai', 'recommendation', time.monotonic(), status='fallback',
                   model='model-a', error_code='response_incomplete')
        store.finish(fallback, 'success')
        current = store.begin('dispute_prepare')
        store.step(current, 'openai', 'dispute', time.monotonic(), input_tokens=100, output_tokens=25)
        store.finish(current, 'success')
        self.assertIsNone(store.detail(old['id']))
        self.assertEqual(store.detail(fallback['id'])['status'], 'fallback')
        self.assertIsNone(store.detail(fallback['id'])['input_tokens'])
        self.assertEqual(store.detail(current['id'])['input_tokens'], 100)
        self.assertEqual(store.list(status='fallback')['total'], 1)
        self.assertEqual(store.summary()['flows']['dispute_prepare']['output_tokens'], 25)

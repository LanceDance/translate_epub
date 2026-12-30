"""Exercise a text-only gateway without uploading any book."""
import os
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch

import book_translator as bt


class CompatibleTests(unittest.TestCase):
    @patch.dict(os.environ, {'OPENAI_API_KEY': 'cloud', 'OPENAI_BASE_URL': 'https://unused.invalid'})
    @patch('openai.OpenAI')
    def test_local_chat_and_usage(self, sdk):
        api = bt.API('compatible', 'local', None, base_url='http://localhost:8000/v1',
                     models={'analysis': 'team/reader'})
        self.assertEqual(sdk.call_args.kwargs['base_url'], 'http://localhost:8000/v1')
        self.assertEqual(sdk.call_args.kwargs['api_key'], 'local')
        create = sdk.return_value.chat.completions.create
        choice = NS(finish_reason='stop', message=NS(content='Překlad'))
        create.return_value = NS(choices=[choice], usage=NS(prompt_tokens=15, completion_tokens=4))
        text = '中世の書物 🦋' * 200
        self.assertEqual(api.ask('Translate', text, phase='analysis'), 'Překlad')
        self.assertEqual(create.call_args.kwargs['messages'][1]['content'], text)
        self.assertEqual(create.call_args.kwargs['model'], 'team/reader')
        self.assertEqual(api.phase_cost('analysis')['input_tokens'], 15)
        self.assertIsNone(api.total_cost())
        sdk.return_value.responses.create.assert_not_called()

    @patch('openai.OpenAI')
    def test_truncated_result_cannot_be_published(self, sdk):
        api = bt.API('compatible', 'gpt-5.6-sol', 'custom', base_url='https://example.org/v1')
        self.assertEqual(sdk.call_args.kwargs['api_key'], 'custom')
        create = sdk.return_value.chat.completions.create
        create.return_value = NS(choices=[NS(finish_reason='length', message=NS(content='half'))], usage=None)
        with self.assertRaises(bt.OutputIncompleteError):
            api.ask('Translate', 'book')
        create.assert_called_once()
        self.assertIsNone(api.phase_cost('translation')['cost_usd'])

    @patch('openai.OpenAI')
    def test_missing_endpoint(self, sdk):
        with self.assertRaises(ValueError):
            bt.API('compatible', 'local', None)
        sdk.assert_not_called()

    @patch('openai.OpenAI')
    def test_openai_still_uses_responses(self, sdk):
        api = bt.API('openai', 'model', 'test')
        sdk.return_value.responses.create.return_value = NS(output_text='done', usage=None)
        self.assertEqual(api.ask('Translate', 'book'), 'done')
        sdk.return_value.chat.completions.create.assert_not_called()

    @patch('openai.OpenAI')
    def test_disconnect_does_not_replay_the_submission(self, sdk):
        api = bt.API('compatible', 'local', None, base_url='http://localhost:8000/v1')
        create = sdk.return_value.chat.completions.create
        create.side_effect = TimeoutError('no reply')
        with self.assertRaises(TimeoutError):
            api.ask('Translate', 'book')
        create.assert_called_once()

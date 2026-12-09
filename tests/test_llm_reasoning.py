"""Verify provider reasoning settings without credentials or network calls."""
import ast
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch


class LLMReasoning(unittest.TestCase):
    def setUp(self):
        config = types.ModuleType('config')
        config_path = Path(__file__).resolve().parents[1] / 'annotation_app' / 'config.py'
        for node in ast.parse(config_path.read_text(encoding="utf-8")).body:
            if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == "NATIVE_LANGUAGE_CODE"
                for target in node.targets
            ):
                config.NATIVE_LANGUAGE_CODE = ast.literal_eval(node.value)
        self.language = config.NATIVE_LANGUAGE_CODE
        config.KEYS = {name: 'fake-key' for name in (
            'GROQ_QWEN_API_KEY', 'OPENROUTER_GEMMA_API_KEY',
            'OPENROUTER_LLAMA_API_KEY', 'OPENROUTER_DEEPSEEK_API_KEY',
        )}
        path = Path(__file__).resolve().parents[1] / 'annotation_app' / 'llm.py'
        spec = importlib.util.spec_from_file_location('isolated_llm_reasoning', path)
        self.module = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {'config': config}):
            spec.loader.exec_module(self.module)

    def assert_unchanged_constraints(self, kwargs):
        self.assertEqual(kwargs['messages'][0], {
            'role': 'system',
            'content': 'Answer in no more than 150 words in English.',
        })
        self.assertEqual(kwargs['messages'][1], {'role': 'user', 'content': 'Test prompt'})
        for name in ('temperature', 'max_tokens', 'max_completion_tokens'):
            self.assertNotIn(name, kwargs)

    def test_groq_models_reason_with_only_final_answer_returned(self):
        for function, model in (
            ('generate_qwen_output', 'qwen/qwen3.8-27b'),
        ):
            with self.subTest(model=model):
                client = Mock()
                client.chat.completions.create.return_value.choices = [
                    types.SimpleNamespace(finish_reason='stop', message=types.SimpleNamespace(
                        content='Final answer', reasoning='Private reasoning'))
                ]
                with patch.object(self.module, 'OpenAI', return_value=client):
                    self.assertEqual(getattr(self.module, function)('Test prompt'), 'Final answer')
                kwargs = client.chat.completions.create.call_args.kwargs
                self.assertEqual(kwargs['model'], model)
                self.assertEqual(kwargs['reasoning_effort'], 'medium')
                self.assertEqual(kwargs['extra_body'], {'include_reasoning': False})
                self.assert_unchanged_constraints(kwargs)

    def test_openrouter_models_both_send_reasoning_enabled(self):
        for function, model in (
            ('generate_gemma_output', 'google/gemma-4-31b-it'),
            ('generate_llama_output', 'meta-llama/llama-4-maverick'),
            ('generate_deepseek_output', 'deepseek/deepseek-v3.2'),
        ):
            with self.subTest(model=model):
                response = Mock()
                response.json.return_value = {'choices': [{
                    'finish_reason': 'stop',
                    'message': {'content': 'Final answer', 'reasoning': 'Private reasoning'},
                }]}
                with patch.object(self.module.requests, 'post', return_value=response) as post:
                    self.assertEqual(getattr(self.module, function)('Test prompt'), 'Final answer')
                response.raise_for_status.assert_called_once()
                payload = post.call_args.kwargs['json']
                self.assertEqual(payload['model'], model)
                if model == 'google/gemma-4-31b-it':
                    self.assertEqual(post.call_args.kwargs['headers']['Authorization'], 'Bearer fake-key')
                self.assertEqual(payload['reasoning'], {'enabled': True})
                self.assert_unchanged_constraints(payload)


    def test_native_language_and_word_limit_reach_all_four_models(self):
        self.assertEqual(self.language, "Singlish")
        for function, groq in (
            ("generate_qwen_output", True),
            ("generate_gemma_output", False),
            ("generate_llama_output", False),
            ("generate_deepseek_output", False),
        ):
            with self.subTest(function=function):
                client = Mock()
                client.chat.completions.create.return_value.choices = [
                    types.SimpleNamespace(finish_reason="stop", message=types.SimpleNamespace(
                        content="Native answer"))
                ]
                response = Mock()
                response.json.return_value = {"choices": [{
                    "finish_reason": "stop", "message": {"content": "Native answer"}
                }]}
                with patch.object(self.module, "OpenAI", return_value=client), patch.object(
                    self.module.requests, "post", return_value=response
                ) as post:
                    answer = getattr(self.module, function)("Native prompt", native=True)
                self.assertEqual(answer, "Native answer")
                payload = (client.chat.completions.create.call_args.kwargs if groq
                           else post.call_args.kwargs["json"])
                self.assertEqual(payload["messages"][0], {
                    "role": "system",
                    "content": f"Answer in no more than 150 words in {self.language}.",
                })
                self.assertEqual(payload["messages"][1]["content"], "Native prompt")


if __name__ == '__main__':
    unittest.main()

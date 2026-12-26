"""Verify final model routing, credentials, reasoning, and language without network."""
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
        root = Path(__file__).resolve().parents[1] / 'annotation_app'
        for node in ast.parse((root / 'config.py').read_text(encoding='utf-8')).body:
            if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == 'NATIVE_LANGUAGE_CODE' for t in node.targets
            ):
                config.NATIVE_LANGUAGE_CODE = ast.literal_eval(node.value)
        config.KEYS = {name: 'fake-' + name for name in (
            'GROQ_QWEN_API_KEY', 'OPENROUTER_GEMMA_API_KEY',
            'OPENROUTER_LLAMA_API_KEY', 'OPENROUTER_DEEPSEEK_API_KEY',
        )}
        self.config = config
        spec = importlib.util.spec_from_file_location('isolated_llm_reasoning', root / 'llm.py')
        self.module = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {'config': config}):
            spec.loader.exec_module(self.module)

    def response(self):
        response = Mock()
        response.json.return_value = {'choices': [{
            'finish_reason': 'stop',
            'message': {'content': 'Final answer', 'reasoning': 'Private reasoning'},
        }]}
        return response

    def test_final_models_and_both_prompt_languages(self):
        expected = [
            ('generate_qwen_output', 'qwen/qwen3.5-122b-a10b', 'OPENROUTER_GEMMA_API_KEY'),
            ('generate_gemma_output', 'google/gemma-4-31b-it', 'OPENROUTER_GEMMA_API_KEY'),
            ('generate_llama_output', 'openai/gpt-oss-120b', 'OPENROUTER_LLAMA_API_KEY'),
            ('generate_deepseek_output', 'deepseek/deepseek-v4-flash-0731', 'OPENROUTER_DEEPSEEK_API_KEY'),
        ]
        for function, model, key in expected:
            for native in (False, True):
                with self.subTest(model=model, native=native):
                    response = self.response()
                    with patch.object(self.module.requests, 'post', return_value=response) as post:
                        self.assertEqual(getattr(self.module, function)('Test prompt', native=native), 'Final answer')
                    response.raise_for_status.assert_called_once()
                    self.assertEqual(post.call_args.args[0], 'https://openrouter.ai/api/v1/chat/completions')
                    kwargs = post.call_args.kwargs
                    self.assertEqual(kwargs['headers']['Authorization'], 'Bearer fake-' + key)
                    payload = kwargs['json']
                    self.assertEqual(payload['model'], model)
                    self.assertEqual(payload['reasoning'], {'enabled': True})
                    system = (self.module.NATIVE_SYSTEM_PROMPT.format(language_code=self.config.NATIVE_LANGUAGE_CODE)
                              if native else 'Answer in no more than 150 words in English.')
                    self.assertEqual(payload['messages'], [
                        {'role': 'system', 'content': system},
                        {'role': 'user', 'content': 'Test prompt'},
                    ])
                    self.assertEqual(kwargs['timeout'], 90)
                    for name in ('temperature', 'max_tokens', 'max_completion_tokens'):
                        self.assertNotIn(name, payload)

    def test_dedicated_keys_override_compatible_openrouter_keys(self):
        for function, key in [('generate_qwen_output', 'OPENROUTER_QWEN_API_KEY'),
                              ('generate_llama_output', 'OPENROUTER_GPT_OSS_API_KEY')]:
            with self.subTest(function=function):
                with patch.dict(self.module.KEYS, {key: 'dedicated-key'}), patch.object(
                    self.module.requests, 'post', return_value=self.response()
                ) as post:
                    getattr(self.module, function)('Test prompt')
                self.assertEqual(post.call_args.kwargs['headers']['Authorization'], 'Bearer dedicated-key')

    def test_missing_openrouter_keys_never_send_groq_credentials(self):
        with patch.dict(self.module.KEYS, {'GROQ_QWEN_API_KEY': 'groq-only'}, clear=True), patch.object(
            self.module.requests, 'post'
        ) as post:
            with self.assertRaisesRegex(ValueError, 'OPENROUTER_QWEN_API_KEY'):
                self.module.generate_qwen_output('Test prompt')
            with self.assertRaisesRegex(ValueError, 'OPENROUTER_GPT_OSS_API_KEY'):
                self.module.generate_llama_output('Test prompt')
            post.assert_not_called()

    def test_provider_failure_does_not_fall_back_to_another_model(self):
        response = self.response()
        response.raise_for_status.side_effect = RuntimeError('provider failure')
        with patch.object(self.module.requests, 'post', return_value=response) as post:
            with self.assertRaisesRegex(RuntimeError, 'provider failure'):
                self.module.generate_deepseek_output('Test prompt')
            self.assertEqual(post.call_count, 1)

    def test_new_record_metadata_matches_final_models(self):
        root = Path(__file__).resolve().parents[1] / 'annotation_app'
        tree = ast.parse((root / 'storage.py').read_text(encoding='utf-8'))
        mapping = next(n for n in ast.walk(tree) if isinstance(n, ast.Dict) and any(
            isinstance(k, ast.Constant) and k.value == 'model_mapping' for k in n.keys
        ))
        value = next(v for k, v in zip(mapping.keys, mapping.values)
                     if isinstance(k, ast.Constant) and k.value == 'model_mapping')
        meta = ast.literal_eval(value)
        self.assertEqual([meta[k]['model'] for k in ('gemini', 'gpt', 'llama', 'deepseek')], [
            'qwen/qwen3.5-122b-a10b', 'google/gemma-4-31b-it',
            'openai/gpt-oss-120b', 'deepseek/deepseek-v4-flash-0731',
        ])
        self.assertTrue(all(m['provider'] == 'openrouter' for m in meta.values()))


if __name__ == '__main__':
    unittest.main()

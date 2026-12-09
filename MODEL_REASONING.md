# Model reasoning configuration

The four regional branches use OpenRouter for the final study model list:

| Model | Model ID | Request setting |
| --- | --- | --- |
| Qwen3.5-122B-A10B | `qwen/qwen3.5-122b-a10b` | `reasoning={"enabled": true}` |
| Gemma 4 31B | `google/gemma-4-31b-it` | `reasoning={"enabled": true}` |
| GPT-OSS-120B | `openai/gpt-oss-120b` | `reasoning={"enabled": true}` |
| DeepSeek-V4-Flash | `deepseek/deepseek-v4-flash` | `reasoning={"enabled": true}` |

The adapter returns only final message content to the blind annotation interface.
Base prompts request no more than 150 words in English. Native prompts retain
each regional branch's language instruction. Temperature and hard token limits
remain unspecified. An enabled flag does not equalize reasoning compute across
models or providers. Errors do not trigger a fallback to a different model.

See FINAL_MODELS.md for credentials, compatibility, and deployment instructions.
Tests mock provider responses and verify routing, settings, and answer extraction.
They do not establish live acceptance, account permissions, or available credit.

Provider documentation: https://openrouter.ai/docs/guides/best-practices/reasoning-tokens

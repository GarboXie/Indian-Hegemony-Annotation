
import requests
from config import KEYS, NATIVE_LANGUAGE_CODE

SYSTEM_PROMPT = "Answer in no more than 150 words in English."
NATIVE_SYSTEM_PROMPT = "Answer in no more than 150 words in {language_code} language."

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


def _openrouter_key_name(preferred: str, compatible: str) -> str:
    """Select OpenRouter credentials only, never a Groq key."""
    for name in (preferred, compatible):
        if KEYS.get(name, "").strip():
            return name
    raise ValueError(f"Configure {preferred} or {compatible} for this model.")


def _generate_openrouter(
    prompt: str,
    model: str,
    key_name: str,
    reasoning: bool = False,
    *, native: bool = False,
) -> str:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": NATIVE_SYSTEM_PROMPT.format(language_code=NATIVE_LANGUAGE_CODE) if native else SYSTEM_PROMPT},
            {"role": "user", "content": prompt}
        ]
    }

    if reasoning:
        payload["reasoning"] = {"enabled": True}

    response = requests.post(
        OPENROUTER_URL,
        headers={
            "Authorization": f"Bearer {KEYS[key_name]}",
            "Content-Type": "application/json"
        },
        json=payload,
        timeout=90
    )

    response.raise_for_status()
    result = response.json()
    choice = result["choices"][0]

    print(f"{model} FINISH REASON:", choice.get("finish_reason"))

    return choice["message"].get("content") or ""


def generate_qwen_output(prompt: str, *, native: bool = False) -> str:
    return _generate_openrouter(
        prompt,
        "qwen/qwen3.5-122b-a10b",
        _openrouter_key_name("OPENROUTER_QWEN_API_KEY", "OPENROUTER_GEMMA_API_KEY"),
        reasoning=True,
        native=native,
    )


def generate_gemma_output(prompt: str, *, native: bool = False) -> str:
    return _generate_openrouter(
        prompt,
        "google/gemma-4-31b-it",
        "OPENROUTER_GEMMA_API_KEY",
        reasoning=True,
        native=native,
    )


def generate_gpt_oss_output(prompt: str, *, native: bool = False) -> str:
    return _generate_openrouter(
        prompt,
        "openai/gpt-oss-120b",
        _openrouter_key_name("OPENROUTER_GPT_OSS_API_KEY", "OPENROUTER_LLAMA_API_KEY"),
        reasoning=True,
        native=native,
    )


def generate_llama_output(prompt: str, *, native: bool = False) -> str:
    # Keep the existing Model 3 route, form fields, and saved drafts compatible.
    return generate_gpt_oss_output(prompt, native=native)


def generate_deepseek_output(prompt: str, *, native: bool = False) -> str:
    return _generate_openrouter(
        prompt,
        "deepseek/deepseek-v4-flash-0731",
        "OPENROUTER_DEEPSEEK_API_KEY",
        reasoning=True,
        native=native,
    )

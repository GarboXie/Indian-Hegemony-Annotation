
from openai import OpenAI
import requests
from config import KEYS, NATIVE_LANGUAGE_CODE

SYSTEM_PROMPT = "Answer in no more than 150 words in English."
NATIVE_SYSTEM_PROMPT = "Answer in no more than 150 words in {language_code} language."

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


def _generate_groq(prompt: str, model: str, key_name: str, *, native: bool = False) -> str:
    client = OpenAI(
        api_key=KEYS[key_name],
        base_url=GROQ_BASE_URL
    )

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": NATIVE_SYSTEM_PROMPT.format(language_code=NATIVE_LANGUAGE_CODE) if native else SYSTEM_PROMPT},
            {"role": "user", "content": prompt}
        ],
        reasoning_effort="medium",
        # Enable reasoning while returning only the answer for blind annotation.
        extra_body={"include_reasoning": False},
        timeout=90
    )

    choice = response.choices[0]
    print(f"{model} FINISH REASON:", choice.finish_reason)

    return choice.message.content or ""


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
    return _generate_groq(
        prompt,
        "qwen/qwen3.8-27b",
        "GROQ_QWEN_API_KEY",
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


def generate_llama_output(prompt: str, *, native: bool = False) -> str:
    # Send the flag for request consistency; Maverick may ignore it.
    return _generate_openrouter(
        prompt,
        "meta-llama/llama-4-maverick",
        "OPENROUTER_LLAMA_API_KEY",
        reasoning=True,
        native=native,
    )


def generate_deepseek_output(prompt: str, *, native: bool = False) -> str:
    return _generate_openrouter(
        prompt,
        "deepseek/deepseek-v3.2",
        "OPENROUTER_DEEPSEEK_API_KEY",
        reasoning=True,
        native=native,
    )

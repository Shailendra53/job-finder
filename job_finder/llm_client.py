import os
from job_finder.config import (
    LLM_BACKEND,
    OLLAMA_MODEL,
    LM_STUDIO_BASE_URL,
    LM_STUDIO_MODEL,
    OPENAI_API_KEY,
    OPENAI_MODEL,
    ANTHROPIC_API_KEY,
    ANTHROPIC_MODEL,
    GEMINI_API_KEY,
    GEMINI_MODEL,
    LLM_THREAD_CAP,
    LLM_FALLBACK_THREADS,
)

_LLM_THREADS = min(LLM_THREAD_CAP, (os.cpu_count() or LLM_FALLBACK_THREADS) // 2)

_BACKENDS = {"ollama", "lmstudio", "openai", "anthropic", "gemini"}


def chat(prompt: str) -> str:
    """Send a prompt to the configured LLM backend and return the response text."""
    if LLM_BACKEND not in _BACKENDS:
        raise ValueError(f"Unknown LLM_BACKEND '{LLM_BACKEND}'. Choose from: {', '.join(sorted(_BACKENDS))}")
    return {
        "ollama":    _ollama_chat,
        "lmstudio":  _lmstudio_chat,
        "openai":    _openai_chat,
        "anthropic": _anthropic_chat,
        "gemini":    _gemini_chat,
    }[LLM_BACKEND](prompt)


def _ollama_chat(prompt: str) -> str:
    import ollama
    response = ollama.chat(
        model=OLLAMA_MODEL,
        messages=[{"role": "user", "content": prompt}],
        options={"temperature": 0.0, "num_thread": _LLM_THREADS},
    )
    return response["message"]["content"].strip()


def _lmstudio_chat(prompt: str) -> str:
    from openai import OpenAI
    client = OpenAI(base_url=LM_STUDIO_BASE_URL, api_key="lm-studio")
    response = client.chat.completions.create(
        model=LM_STUDIO_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.0,
    )
    return response.choices[0].message.content.strip()


def _openai_chat(prompt: str) -> str:
    from openai import OpenAI
    client = OpenAI(api_key=OPENAI_API_KEY)
    response = client.chat.completions.create(
        model=OPENAI_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.0,
    )
    return response.choices[0].message.content.strip()


def _anthropic_chat(prompt: str) -> str:
    import anthropic
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    response = client.messages.create(
        model=ANTHROPIC_MODEL,
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text.strip()


def _gemini_chat(prompt: str) -> str:
    import google.generativeai as genai
    genai.configure(api_key=GEMINI_API_KEY)
    model = genai.GenerativeModel(
        GEMINI_MODEL,
        generation_config={"temperature": 0.0},
    )
    response = model.generate_content(prompt)
    return response.text.strip()

# llm.py - one chat call. Change LLM_MODEL later to switch provider.
# Aryan. Drafted in Cursor to match the watcher style.
# Prompt: "Use one library so Gemini, OpenRouter, and open-source models share the same call."

import os

# LiteLLM needs provider/model. LLM_PROVIDER and LLM_MODEL in .env are joined here.
TEMPERATURE = 0.2
DEFAULT_PROVIDER = "groq"
DEFAULT_MODEL = "qwen/qwen3.8-27b"
ENV_PATH = os.path.join(os.path.dirname(__file__), "..", ".env")


def load_env():
    # repo-root .env, without overriding variables already set in the shell
    if not os.path.exists(ENV_PATH):
        return
    with open(ENV_PATH, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value


def config():
    # LLM_PROVIDER is groq, ollama, gemini, openai, openrouter, ...
    # LLM_MODEL is that host's model id. LLM_API_KEY and LLM_API_BASE override it when set.
    load_env()
    provider = os.environ.get("LLM_PROVIDER", DEFAULT_PROVIDER).strip()
    model = os.environ.get("LLM_MODEL", DEFAULT_MODEL).strip()
    if provider and not model.startswith(provider + "/"):
        model = provider + "/" + model
    base = os.environ.get("LLM_API_BASE", "").strip()
    key = os.environ.get("LLM_API_KEY", "").strip()
    return model, base, key


def number(name, default):
    # positive integers from .env; anything else keeps the default
    load_env()
    raw = os.environ.get(name, "").strip()
    try:
        value = int(raw)
    except ValueError:
        return default
    if value < 1:
        return default
    return value


def ask(prompt, max_tokens=400):
    import litellm

    model, base, key = config()
    kwargs = {
        "model": model,
        "temperature": TEMPERATURE,
        "max_tokens": max_tokens,
        "messages": [
            {"role": "system", "content": "Reply with JSON only."},
            {"role": "user", "content": prompt},
        ],
    }
    if key:
        kwargs["api_key"] = key
    if base:
        kwargs["api_base"] = base
    response = litellm.completion(**kwargs)
    content = response.choices[0].message.content
    return content or ""

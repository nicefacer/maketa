"""
Provider-agnostic LLM client.

One place the whole app talks to an LLM, so you can plug in ANY model/provider by
config alone — no code changes:

  * OpenAI-compatible (default): OpenAI, OpenRouter, Together, Groq, DeepSeek,
    Mistral, local Ollama/vLLM/LM Studio — anything exposing /chat/completions.
      LLM_PROVIDER=openai
      LLM_BASE_URL=https://openrouter.ai/api/v1   (or http://localhost:11434/v1 for Ollama)
      LLM_API_KEY=...                              (any placeholder for local)
      LLM_MODEL=meta-llama/llama-3.3-70b-instruct
  * Anthropic native:
      LLM_PROVIDER=anthropic
      LLM_API_KEY=sk-ant-...   (or ANTHROPIC_API_KEY)
      LLM_MODEL=claude-3-5-haiku-20241022

If LLM_PROVIDER is unset ("auto"), it infers from whichever keys are present so the
existing ANTHROPIC_API_KEY / OPENAI_API_KEY setups keep working unchanged.
"""
import re
from typing import Optional

import httpx

from app.core.config import settings

_DEFAULT_MODELS = {
    "anthropic": "claude-3-5-haiku-20241022",
    "openai": "gpt-4o-mini",
}


def _resolve() -> dict:
    """Return {provider, base_url, api_key, model} from config (auto-inferring)."""
    provider = (settings.LLM_PROVIDER or "auto").lower().strip()
    if provider in ("", "auto"):
        if settings.LLM_BASE_URL or settings.LLM_API_KEY:
            provider = "openai"          # generic OpenAI-compatible endpoint
        elif settings.ANTHROPIC_API_KEY:
            provider = "anthropic"
        elif settings.OPENAI_API_KEY:
            provider = "openai"
        else:
            provider = "none"

    if provider == "ollama":             # sugar for a local OpenAI-compatible server
        provider = "openai"
        base = settings.LLM_BASE_URL or "http://localhost:11434/v1"
        return {"provider": "openai", "base_url": base,
                "api_key": settings.LLM_API_KEY or "ollama",
                "model": settings.LLM_MODEL or "llama3.2"}

    if provider == "anthropic":
        return {
            "provider": "anthropic",
            "base_url": (settings.LLM_BASE_URL or "https://api.anthropic.com").rstrip("/"),
            "api_key": settings.LLM_API_KEY or settings.ANTHROPIC_API_KEY,
            "model": settings.LLM_MODEL or _DEFAULT_MODELS["anthropic"],
        }
    if provider == "openai":
        model = settings.LLM_MODEL or settings.SCRAPING_MODEL or _DEFAULT_MODELS["openai"]
        return {
            "provider": "openai",
            "base_url": (settings.LLM_BASE_URL or "https://api.openai.com/v1").rstrip("/"),
            "api_key": settings.LLM_API_KEY or settings.OPENAI_API_KEY,
            "model": model.split("/")[-1] if not settings.LLM_BASE_URL else model,
        }
    return {"provider": "none", "base_url": "", "api_key": "", "model": ""}


def is_configured() -> bool:
    """True if a completion can be attempted (a key, or a keyless local base URL)."""
    cfg = _resolve()
    if cfg["provider"] == "none":
        return False
    # Local endpoints may not need a real key; a base_url is enough.
    return bool(cfg["api_key"] or cfg["base_url"].startswith("http://"))


def active_model() -> str:
    return _resolve().get("model", "")


async def complete(prompt: str, system: Optional[str] = None,
                   max_tokens: int = 1024, temperature: float = 0.3) -> str:
    """Send one prompt, return the model's text. Raises on transport/HTTP error."""
    cfg = _resolve()
    if cfg["provider"] == "none":
        raise RuntimeError("No LLM configured")

    if cfg["provider"] == "anthropic":
        return await _anthropic(cfg, prompt, system, max_tokens, temperature)
    return await _openai_compatible(cfg, prompt, system, max_tokens, temperature)


async def complete_json(prompt: str, system: Optional[str] = None,
                        max_tokens: int = 1024, temperature: float = 0.2) -> str:
    """Same as complete but nudges toward pure JSON and strips code fences."""
    text = await complete(prompt, system=system, max_tokens=max_tokens, temperature=temperature)
    m = re.search(r"\{.*\}|\[.*\]", text, re.DOTALL)
    return m.group(0) if m else text


async def _openai_compatible(cfg, prompt, system, max_tokens, temperature) -> str:
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    headers = {"Content-Type": "application/json"}
    if cfg["api_key"]:
        headers["Authorization"] = f"Bearer {cfg['api_key']}"
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{cfg['base_url']}/chat/completions",
            headers=headers,
            json={"model": cfg["model"], "messages": messages,
                  "temperature": temperature, "max_tokens": max_tokens},
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]


async def _anthropic(cfg, prompt, system, max_tokens, temperature) -> str:
    body = {"model": cfg["model"], "max_tokens": max_tokens, "temperature": temperature,
            "messages": [{"role": "user", "content": prompt}]}
    if system:
        body["system"] = system
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{cfg['base_url']}/v1/messages",
            headers={"x-api-key": cfg["api_key"], "anthropic-version": "2023-06-01",
                     "Content-Type": "application/json"},
            json=body, timeout=60,
        )
        resp.raise_for_status()
        return resp.json()["content"][0]["text"]

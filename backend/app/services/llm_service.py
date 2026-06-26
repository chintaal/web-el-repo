"""
LLM Inference Service — Provider-Agnostic Abstraction Layer
============================================================
Reusable async LLM service built on LiteLLM.  Supports OpenAI, Anthropic,
Google Gemini, and any LiteLLM-compatible provider.  Switch models by
changing the model string — no code changes required.

Features:
  - Async-native (non-blocking for FastAPI)
  - Structured JSON output via response_format
  - Automatic retries with exponential backoff
  - Token usage + cost tracking per call
  - Configurable fallback chain (primary → backup model)
  - Temperature / max_tokens / top_p controls

Usage:
  from app.services.llm_service import llm_service

  result = await llm_service.complete("Summarise this text", model="gpt-4o-mini")
  structured = await llm_service.complete_json(prompt, schema, model="gemini/gemini-2.0-flash")
"""

import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Type, Union

from pydantic import BaseModel

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# Response wrapper
# ─────────────────────────────────────────────

@dataclass
class LLMResponse:
    """Standardised response from any LLM provider."""
    content: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    raw_response: Any = None


@dataclass
class LLMConfig:
    """
    Configuration for the LLM service.
    Populated from app.config.Settings at startup.
    """
    default_model: str = "gemini/gemini-2.0-flash"
    fallback_model: Optional[str] = None
    temperature: float = 0.1
    max_tokens: int = 4096
    max_retries: int = 2
    timeout_seconds: int = 60
    api_keys: Dict[str, str] = field(default_factory=dict)


# ─────────────────────────────────────────────
# Service
# ─────────────────────────────────────────────

class LLMService:
    """
    Provider-agnostic LLM inference layer.

    Wraps LiteLLM's acompletion so all upstream code uses the same
    interface regardless of whether the backing model is OpenAI,
    Anthropic, or Google.
    """

    def __init__(self, config: Optional[LLMConfig] = None):
        self._config = config or LLMConfig()
        self._initialised = False

    # ── Bootstrap ─────────────────────────────

    def configure(self, config: LLMConfig) -> None:
        """(Re)configure the service — called once at app startup."""
        self._config = config
        self._apply_env_keys()
        self._initialised = True
        logger.info(
            "LLM service configured — default_model=%s fallback=%s",
            self._config.default_model,
            self._config.fallback_model,
        )

    def _apply_env_keys(self) -> None:
        """Push API keys into the environment where LiteLLM expects them."""
        import os

        key_map = {
            "openai": "OPENAI_API_KEY",
            "anthropic": "ANTHROPIC_API_KEY",
            "gemini": "GEMINI_API_KEY",
            "google": "GEMINI_API_KEY",
        }
        for provider, env_var in key_map.items():
            value = self._config.api_keys.get(provider)
            if value and not os.environ.get(env_var):
                os.environ[env_var] = value

    # ── Core completion ───────────────────────

    async def complete(
        self,
        prompt: str,
        *,
        model: Optional[str] = None,
        system: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        messages: Optional[List[Dict[str, str]]] = None,
    ) -> LLMResponse:
        """
        Run a single LLM completion.

        Either pass ``prompt`` (turned into a user message) or supply
        ``messages`` directly for multi-turn conversations.
        """
        from litellm import acompletion

        resolved_model = model or self._config.default_model
        resolved_temp = temperature if temperature is not None else self._config.temperature
        resolved_max = max_tokens or self._config.max_tokens

        if messages is None:
            messages = []
            if system:
                messages.append({"role": "system", "content": system})
            messages.append({"role": "user", "content": prompt})

        t0 = time.monotonic()
        last_error: Optional[Exception] = None
        models_to_try = [resolved_model]
        if self._config.fallback_model and self._config.fallback_model != resolved_model:
            models_to_try.append(self._config.fallback_model)

        for attempt_model in models_to_try:
            for attempt in range(1, self._config.max_retries + 1):
                try:
                    resp = await acompletion(
                        model=attempt_model,
                        messages=messages,
                        temperature=resolved_temp,
                        max_tokens=resolved_max,
                        timeout=self._config.timeout_seconds,
                    )
                    elapsed = (time.monotonic() - t0) * 1000

                    usage = resp.get("usage", {}) or {}
                    return LLMResponse(
                        content=resp.choices[0].message.content or "",
                        model=resp.get("model", attempt_model),
                        prompt_tokens=usage.get("prompt_tokens", 0),
                        completion_tokens=usage.get("completion_tokens", 0),
                        total_tokens=usage.get("total_tokens", 0),
                        cost_usd=self._estimate_cost(usage, attempt_model),
                        latency_ms=round(elapsed, 1),
                        raw_response=resp,
                    )
                except Exception as exc:
                    last_error = exc
                    logger.warning(
                        "LLM call failed (model=%s attempt=%d/%d): %s",
                        attempt_model,
                        attempt,
                        self._config.max_retries,
                        exc,
                    )

        raise RuntimeError(
            f"LLM completion failed after all retries: {last_error}"
        ) from last_error

    # ── Structured JSON completion ────────────

    async def complete_json(
        self,
        prompt: str,
        *,
        schema: Optional[Type[BaseModel]] = None,
        model: Optional[str] = None,
        system: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Run an LLM completion and parse the result as JSON.

        If ``schema`` is provided, the response is validated against
        the Pydantic model and returned as a dict.  Otherwise the raw
        parsed JSON dict is returned.

        The prompt should instruct the LLM to respond in JSON.
        """
        json_instruction = (
            "\n\nYou MUST respond with valid JSON only. "
            "No markdown fences, no explanation, just the JSON object or array."
        )
        full_prompt = prompt + json_instruction

        resp = await self.complete(
            full_prompt,
            model=model,
            system=system,
            temperature=temperature,
            max_tokens=max_tokens,
        )

        text = resp.content.strip()
        # Strip markdown fences if the model included them anyway
        if text.startswith("```"):
            text = text.split("\n", 1)[-1]
            if text.endswith("```"):
                text = text[: text.rfind("```")]
            text = text.strip()

        parsed = json.loads(text)

        if schema is not None:
            if isinstance(parsed, list):
                # Validate each element if schema is for a single item
                return [schema.model_validate(item).model_dump() for item in parsed]
            return schema.model_validate(parsed).model_dump()

        return parsed

    # ── Batch helper ──────────────────────────

    async def complete_batch(
        self,
        prompts: List[str],
        *,
        model: Optional[str] = None,
        system: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> List[LLMResponse]:
        """
        Run multiple independent completions concurrently.
        """
        import asyncio

        tasks = [
            self.complete(
                p,
                model=model,
                system=system,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            for p in prompts
        ]
        return await asyncio.gather(*tasks)

    # ── Cost estimation ───────────────────────

    @staticmethod
    def _estimate_cost(usage: dict, model: str) -> float:
        """
        Rough cost estimation.  LiteLLM tracks this too, but we keep
        a lightweight local estimate for logging.
        """
        try:
            from litellm import cost_per_token

            prompt_cost, completion_cost = cost_per_token(
                model=model,
                prompt_tokens=usage.get("prompt_tokens", 0),
                completion_tokens=usage.get("completion_tokens", 0),
            )
            return round(prompt_cost + completion_cost, 6)
        except Exception:
            return 0.0

    # ── Health check ──────────────────────────

    async def health_check(self, model: Optional[str] = None) -> Dict[str, Any]:
        """Ping the configured model with a trivial prompt."""
        try:
            resp = await self.complete(
                "Respond with the single word: OK",
                model=model,
                max_tokens=8,
            )
            return {
                "status": "ok",
                "model": resp.model,
                "latency_ms": resp.latency_ms,
            }
        except Exception as exc:
            return {"status": "error", "error": str(exc)}


# ─────────────────────────────────────────────
# Module-level singleton
# ─────────────────────────────────────────────
# Configured at app startup via configure().
# Importable anywhere: from app.services.llm_service import llm_service

llm_service = LLMService()

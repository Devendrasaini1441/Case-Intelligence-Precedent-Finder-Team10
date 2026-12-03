"""
Configurable LLM Client supporting Gemini, OpenAI, Anthropic, and offline Mock mode.

Enforces temperature=0.0, structured JSON parsing, response caching for deterministic
reliability, and graceful fallback to mock mode when API keys are absent or calls fail.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from backend.config import get_settings


class LLMClient:
    """Provider-agnostic structured JSON LLM client with offline mock support."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self._cache: dict[str, dict[str, Any]] = {}

    @property
    def active_mode(self) -> str:
        mode = self.settings.llm_mode
        if mode == "gemini" and self.settings.gemini_api_key:
            return "gemini"
        if mode == "openai" and self.settings.openai_api_key:
            return "openai"
        if mode == "anthropic" and self.settings.anthropic_api_key:
            return "anthropic"
        return "mock"

    def _cache_key(self, task: str, system_prompt: str, user_prompt: str) -> str:
        raw = f"{self.active_mode}|{task}|{system_prompt}|{user_prompt}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _strip_json_fences(self, text: str) -> str:
        cleaned = text.strip()
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            cleaned = "\n".join(lines).strip()
        return cleaned

    def generate_json(
        self,
        task: str,
        system_prompt: str,
        user_prompt: str,
        mock_fn: Any,
    ) -> tuple[dict[str, Any], str]:
        """
        Execute structured JSON generation using the configured provider or mock_fn.
        Returns (parsed_json_dict, mode_used).
        """
        key = self._cache_key(task, system_prompt, user_prompt)
        if key in self._cache:
            return self._cache[key], self.active_mode

        mode = self.active_mode
        if mode == "mock":
            result = mock_fn()
            self._cache[key] = result
            return result, "mock"

        try:
            if mode == "gemini":
                result = self._call_gemini(system_prompt, user_prompt)
            elif mode == "openai":
                result = self._call_openai(system_prompt, user_prompt)
            elif mode == "anthropic":
                result = self._call_anthropic(system_prompt, user_prompt)
            else:
                result = mock_fn()
                mode = "mock"
            self._cache[key] = result
            return result, mode
        except Exception:
            # Fail-safe demo reliability: never crash triage if external API errors
            result = mock_fn()
            self._cache[key] = result
            return result, "mock_fallback"

    def _call_gemini(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=self.settings.gemini_api_key)
        response = client.models.generate_content(
            model=self.settings.gemini_model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=self.settings.llm_temperature,
                response_mime_type="application/json",
            ),
        )
        return json.loads(self._strip_json_fences(response.text or "{}"))

    def _call_openai(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        from openai import OpenAI

        client = OpenAI(api_key=self.settings.openai_api_key)
        response = client.chat.completions.create(
            model=self.settings.openai_model,
            temperature=self.settings.llm_temperature,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        content = response.choices[0].message.content or "{}"
        return json.loads(self._strip_json_fences(content))

    def _call_anthropic(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        from anthropic import Anthropic

        client = Anthropic(api_key=self.settings.anthropic_api_key)
        msg = client.messages.create(
            model=self.settings.anthropic_model,
            max_tokens=1500,
            temperature=self.settings.llm_temperature,
            system=system_prompt + "\nReturn ONLY valid JSON with no markdown commentary.",
            messages=[{"role": "user", "content": user_prompt}],
        )
        text = "".join(block.text for block in msg.content if hasattr(block, "text"))
        return json.loads(self._strip_json_fences(text))

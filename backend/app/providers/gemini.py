"""Gemini Vision API provider implementation using the google-genai SDK."""

import asyncio
import json
import re
import time
from typing import Any

from google import genai
from google.genai import types

from app.providers.base import ChartImageInput, ProviderError, VisionProvider
from app.schemas import GeminiTradePlanWire


def _extract_json_dict(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ProviderError(f"Gemini returned invalid JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ProviderError("Gemini response JSON root must be an object.")
    return parsed


_RETRY_DELAYS_SEC = (1.5, 3.5)


def _is_retryable_error(exc: Exception) -> bool:
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if code in (429, 500, 502, 503, 504):
        return True
    msg = str(exc).lower()
    return any(
        token in msg
        for token in (
            "503",
            "429",
            "high demand",
            "overloaded",
            "unavailable",
            "resource_exhausted",
            "try again later",
        )
    )


class GeminiVisionProvider(VisionProvider):
    name = "gemini"

    def __init__(self, api_key: str, model: str = "gemini-3.5-flash-lite") -> None:
        if not api_key or api_key.strip() in {"", "your_gemini_api_key_here"}:
            raise ProviderError(
                "GEMINI_API_KEY is missing. Add it to .env or Settings, or switch provider to 'mock' for offline demo."
            )
        self.api_key = api_key.strip()
        self.model = model.strip() or "gemini-3.5-flash-lite"

    def _call_sync(self, images: list[ChartImageInput], prompt: str) -> dict[str, Any]:
        client = genai.Client(api_key=self.api_key)
        contents: list[Any] = [prompt]
        for idx, img in enumerate(images, start=1):
            contents.append(
                f"Chart #{idx} — Timeframe: {img.timeframe} (filename: {img.filename})"
            )
            contents.append(
                types.Part.from_bytes(data=img.data, mime_type=img.mime_type)
            )

        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=GeminiTradePlanWire,
            temperature=0.1,
        )
        max_attempts = len(_RETRY_DELAYS_SEC) + 1
        response = None
        for attempt in range(1, max_attempts + 1):
            try:
                response = client.models.generate_content(
                    model=self.model,
                    contents=contents,
                    config=config,
                )
                break
            except Exception as exc:
                if attempt < max_attempts and _is_retryable_error(exc):
                    time.sleep(_RETRY_DELAYS_SEC[attempt - 1])
                    continue
                raise ProviderError(f"Gemini API request failed: {exc}") from exc

        text = getattr(response, "text", None)
        if not text:
            raise ProviderError("Gemini API returned an empty response.")
        return _extract_json_dict(text)

    async def analyze_charts(
        self,
        images: list[ChartImageInput],
        prompt: str,
        context: dict | None = None,
    ) -> dict:
        return await asyncio.to_thread(self._call_sync, images, prompt)

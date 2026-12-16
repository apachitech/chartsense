"""Abstract vision provider interface so LLM backends can be swapped cleanly."""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class ChartImageInput:
    data: bytes
    mime_type: str
    timeframe: str
    filename: str


class ProviderError(RuntimeError):
    """Raised when a vision provider fails to produce a valid response."""


class VisionProvider(ABC):
    name: str = "base"

    @abstractmethod
    async def analyze_charts(
        self,
        images: list[ChartImageInput],
        prompt: str,
        context: dict | None = None,
    ) -> dict:
        """Analyze one or more chart screenshots and return raw JSON dict matching RawTradePlan."""
        raise NotImplementedError

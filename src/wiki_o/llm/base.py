from __future__ import annotations

from typing import Any, Protocol


class LLMClient(Protocol):
    def complete_json(self, prompt: str) -> dict[str, Any]:
        ...

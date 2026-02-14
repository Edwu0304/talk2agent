from __future__ import annotations

from typing import Iterable, Protocol


class _HasText(Protocol):
    text: str


def format_segments(segments: Iterable[_HasText]) -> str:
    parts: list[str] = []
    for seg in segments:
        text = getattr(seg, "text", None)
        if text is None:
            raise TypeError("segment.text must be a str, got None")
        if not isinstance(text, str):
            raise TypeError(f"segment.text must be a str, got {type(text)!r}")
        parts.append(text)

    return "".join(parts).strip()


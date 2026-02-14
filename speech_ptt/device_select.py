from __future__ import annotations

from typing import Any, Iterable


def select_input_device_index(devices: Iterable[dict[str, Any]], *, name_pattern: str) -> int:
    """
    Pick the first input device whose name contains name_pattern (case-insensitive).

    devices is expected to look like items from sounddevice.query_devices().
    """
    pat = (name_pattern or "").strip().lower()
    if not pat:
        raise ValueError("name_pattern must be a non-empty string")

    for idx, dev in enumerate(devices):
        try:
            name = str(dev.get("name", ""))
            max_in = int(dev.get("max_input_channels", 0))
        except Exception:
            continue

        if max_in <= 0:
            continue

        if pat in name.lower():
            return idx

    raise ValueError(f"input device not found for name_pattern={name_pattern!r}")


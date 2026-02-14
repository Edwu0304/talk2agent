from __future__ import annotations

from dataclasses import dataclass, field
from threading import Event

import numpy as np


@dataclass
class InMemoryAudioBuffer:
    _chunks: list[np.ndarray] = field(default_factory=list)

    def push(self, chunk: np.ndarray) -> None:
        if chunk.ndim != 1:
            raise ValueError("chunk must be 1-D mono audio")
        if chunk.dtype != np.float32:
            chunk = chunk.astype(np.float32, copy=False)
        self._chunks.append(chunk)

    def concat(self) -> np.ndarray:
        if not self._chunks:
            return np.zeros((0,), dtype=np.float32)
        return np.concatenate(self._chunks, axis=0).astype(np.float32, copy=False)


def record_until_event(*, sample_rate: int, input_device: int | None, stop_event: Event) -> np.ndarray:
    """Record mono float32 audio until stop_event is set."""
    import sounddevice as sd

    buf = InMemoryAudioBuffer()

    def callback(indata, frames, time, status):  # noqa: ARG001
        # indata shape: (frames, channels)
        if status:
            # keep recording; status is informational
            pass
        buf.push(indata.reshape(-1).copy())

    with sd.InputStream(
        samplerate=int(sample_rate),
        channels=1,
        dtype="float32",
        device=input_device,
        callback=callback,
    ):
        stop_event.wait()

    return buf.concat()


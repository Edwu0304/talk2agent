from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import numpy as np


def pcm_f32_to_wav_bytes(audio_f32: np.ndarray, sample_rate: int) -> bytes:
    """Encode mono float32 [-1, 1] audio as a 16-bit PCM WAV."""
    import io
    import wave

    if audio_f32.ndim != 1:
        raise ValueError("audio_f32 must be mono 1-D array")
    if sample_rate <= 0:
        raise ValueError("sample_rate must be positive")

    audio = np.clip(audio_f32, -1.0, 1.0)
    audio_i16 = (audio * 32767.0).astype(np.int16)

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(audio_i16.tobytes())
    return buf.getvalue()


def save_wav(audio_f32: np.ndarray, sample_rate: int, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(pcm_f32_to_wav_bytes(audio_f32, sample_rate))


@dataclass(frozen=True)
class InputDevice:
    index: int
    name: str


def list_input_devices() -> list[InputDevice]:
    import sounddevice as sd

    out: list[InputDevice] = []
    for i, dev in enumerate(sd.query_devices()):
        # max_input_channels == 0 means not an input device
        if int(dev.get("max_input_channels", 0)) > 0:
            out.append(InputDevice(index=i, name=str(dev.get("name", f"device-{i}"))))
    return out


class SoundDeviceRecorder:
    def __init__(self, *, sample_rate: int = 16000, input_device: int | None = None):
        self.sample_rate = int(sample_rate)
        self.input_device = input_device

    def record_until_enter(self) -> np.ndarray:
        """Start recording immediately, stop when user presses Enter, return mono float32 audio."""
        import queue
        import sounddevice as sd

        q: "queue.Queue[np.ndarray]" = queue.Queue()

        def callback(indata, frames, time, status):  # noqa: ARG001
            if status:
                # Status is informational; keep recording.
                pass
            # indata shape: (frames, channels)
            q.put(indata.copy())

        stream = sd.InputStream(
            samplerate=self.sample_rate,
            channels=1,
            dtype="float32",
            device=self.input_device,
            callback=callback,
        )

        with stream:
            input()  # stop signal

        chunks: list[np.ndarray] = []
        while not q.empty():
            chunks.append(q.get_nowait())
        if not chunks:
            return np.zeros((0,), dtype=np.float32)
        audio = np.concatenate(chunks, axis=0).reshape(-1)
        return audio.astype(np.float32, copy=False)

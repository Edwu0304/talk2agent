from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np


@dataclass
class WhisperTranscriber:
    model_name: str = "medium"
    device: str = "auto"  # auto|cpu|cuda
    language: str | None = None

    def transcribe_audio(self, audio_f32: np.ndarray, sample_rate: int) -> str:
        if sample_rate != 16000:
            raise ValueError("This transcriber expects 16000 Hz audio. Re-sample before calling.")
        if audio_f32.ndim != 1:
            raise ValueError("audio must be mono 1-D float32 array")

        import torch
        import whisper

        dev = self.device
        if dev == "auto":
            dev = "cuda" if torch.cuda.is_available() else "cpu"

        model = whisper.load_model(self.model_name, device=dev)
        fp16 = dev == "cuda"

        # Whisper accepts a numpy array of audio samples at 16kHz.
        result: dict[str, Any] = model.transcribe(audio_f32, language=self.language, fp16=fp16)
        text = str(result.get("text", "")).strip()
        return text


from __future__ import annotations

from pathlib import Path
from typing import Protocol


class Recorder(Protocol):
    def record_wav(self, wav_path: Path) -> None: ...


class Transcriber(Protocol):
    def transcribe_wav(self, wav_path: Path) -> str: ...


def run_once(*, recorder: Recorder, transcriber: Transcriber, wav_path: Path) -> str:
    recorder.record_wav(wav_path)
    return transcriber.transcribe_wav(wav_path)


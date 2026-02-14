from __future__ import annotations

from pathlib import Path
from threading import Event, Thread
from typing import Callable, TextIO

import numpy as np

from speech_ptt.audio import save_wav


def run_ptt_stdin(
    *,
    stdin: TextIO,
    record_fn: Callable[[Event], np.ndarray],
    transcribe_fn: Callable[[np.ndarray, int], str],
    samplerate: int,
    save_wav_path: Path | None,
) -> str:
    # 1st line => start (even empty line). EOF => abort.
    if stdin.readline() == "":
        return ""

    stop_event = Event()
    audio_holder: dict[str, np.ndarray] = {"audio": np.zeros((0,), dtype=np.float32)}
    err_holder: dict[str, BaseException | None] = {"err": None}

    def _rec():
        try:
            audio_holder["audio"] = record_fn(stop_event)
        except BaseException as e:
            err_holder["err"] = e

    t = Thread(target=_rec, daemon=True)
    t.start()

    # 2nd line => stop. EOF still stops.
    stdin.readline()
    stop_event.set()
    t.join()

    if err_holder["err"] is not None:
        raise err_holder["err"]

    audio = audio_holder["audio"]
    if save_wav_path is not None:
        save_wav(audio, int(samplerate), save_wav_path)

    if audio.size == 0:
        return ""

    # Guard against hallucinations on near-silence or accidental taps.
    duration_s = float(audio.size) / float(int(samplerate))
    rms = float(np.sqrt(np.mean(np.square(audio)))) if audio.size else 0.0
    if duration_s < 0.25 or rms < 0.0008:
        return ""

    return transcribe_fn(audio, int(samplerate)).strip()

from __future__ import annotations

import time
from pathlib import Path
from threading import Event, Thread
from typing import Callable

import numpy as np

from speech_ptt.audio import save_wav


def run_ptt_stopfile(
    *,
    stopfile: Path,
    record_fn: Callable[[Event], np.ndarray],
    transcribe_fn: Callable[[np.ndarray, int], str],
    samplerate: int,
    save_wav_path: Path | None,
    poll_s: float = 0.05,
) -> str:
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

    # Wait until stopfile appears, then stop recording.
    while not stopfile.exists():
        time.sleep(poll_s)
    stop_event.set()
    t.join()

    if err_holder["err"] is not None:
        raise err_holder["err"]

    audio = audio_holder["audio"]
    if save_wav_path is not None:
        save_wav(audio, int(samplerate), save_wav_path)

    if audio.size == 0:
        return ""

    return transcribe_fn(audio, int(samplerate)).strip()


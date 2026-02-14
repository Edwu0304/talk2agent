from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np

from speech_ptt.transcript import format_segments

_DLL_DIR_HANDLES: list[object] = []


def _add_cuda_dll_dirs_from_sitepackages() -> None:
    """
    Ensure CUDA runtime DLLs installed via pip (e.g. nvidia-cublas-cu12) are discoverable.

    Those wheels typically place DLLs under site-packages/nvidia/*/bin, which is not on PATH
    by default. On Windows, use os.add_dll_directory (preferred) and also prepend PATH for
    libraries that still rely on PATH-based resolution.
    """
    import os

    if os.name != "nt":
        return

    try:
        import site
        from pathlib import Path

        bin_dirs: list[str] = []
        for sp in site.getsitepackages():
            nvidia = Path(sp) / "nvidia"
            if not nvidia.is_dir():
                continue
            for d in nvidia.glob("*/bin"):
                if d.is_dir():
                    bin_dirs.append(str(d))

        if not bin_dirs:
            return

        # os.add_dll_directory entries must be kept alive.
        for d in bin_dirs:
            try:
                _DLL_DIR_HANDLES.append(os.add_dll_directory(d))
            except Exception:
                pass

        # Prepend PATH as a fallback.
        cur = os.environ.get("PATH") or ""
        parts = cur.split(";") if cur else []
        new_parts = [d for d in bin_dirs if d and d not in parts]
        if new_parts:
            os.environ["PATH"] = ";".join(new_parts + parts)
    except Exception:
        # Best-effort only.
        return


@dataclass
class FasterWhisperTranscriber:
    model_name: str = "medium"
    device: str = "auto"  # auto|cpu|cuda
    compute_type: str = "auto"
    language: str | None = None
    beam_size: int = 5
    vad_filter: bool = False

    def __post_init__(self) -> None:
        # Lazy-load the Whisper model on first transcription so recording can start immediately.
        # Model construction can take seconds (or longer) and must not block push-to-talk start.
        from threading import Lock

        self._model = None
        self._model_lock = Lock()

    def _ensure_model(self):
        # Import heavy dependencies only when needed.
        from faster_whisper import WhisperModel

        if self._model is not None:
            return self._model

        with self._model_lock:
            if self._model is not None:
                return self._model

            dev = self.device
            if dev == "auto":
                # Prefer ctranslate2 for CUDA detection to avoid requiring torch.
                try:
                    import ctranslate2

                    dev = "cuda" if int(ctranslate2.get_cuda_device_count()) > 0 else "cpu"
                except Exception:
                    # Best-effort fallback if ctranslate2 isn't available for some reason.
                    try:
                        import torch

                        dev = "cuda" if torch.cuda.is_available() else "cpu"
                    except Exception:
                        dev = "cpu"

            ct = self.compute_type
            if ct == "auto":
                # Reasonable defaults:
                # - cuda: float16 is typically fastest
                # - cpu: int8 reduces CPU cost
                ct = "float16" if dev == "cuda" else "int8"

            if dev == "cuda":
                _add_cuda_dll_dirs_from_sitepackages()

            self._model = WhisperModel(self.model_name, device=dev, compute_type=ct)
            return self._model

    def _with_cuda_fallback(self, fn: Callable[[], str]) -> str:
        """
        On some Windows setups, CUDA is present but runtime DLLs (e.g. cuBLAS) are missing.
        If we hit that specific failure, fall back to CPU once so the user still gets output.
        """
        try:
            return fn()
        except RuntimeError as e:
            msg = str(e)
            if "cublas64_12.dll" not in msg and "cublas" not in msg.lower():
                raise

            # Rebuild model on CPU and retry once.
            self.device = "cpu"
            if self.compute_type == "float16":
                self.compute_type = "int8"
            self._model = None
            model = self._ensure_model()
            return fn()

    def transcribe_audio(self, audio_f32: np.ndarray, sample_rate: int) -> str:
        if sample_rate != 16000:
            raise ValueError("This transcriber expects 16000 Hz audio. Re-sample before calling.")
        if audio_f32.ndim != 1:
            raise ValueError("audio must be mono 1-D float32 array")

        def _do() -> str:
            model = self._ensure_model()
            segments, _info = model.transcribe(
                audio_f32,
                language=self.language,
                beam_size=int(self.beam_size),
                vad_filter=bool(self.vad_filter),
            )
            return format_segments(list(segments))

        return self._with_cuda_fallback(_do)

    def warmup(self) -> None:
        """Load the model into memory ahead of time (useful for daemon mode)."""
        self._ensure_model()

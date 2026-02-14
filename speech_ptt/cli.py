from __future__ import annotations

import argparse


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ptt-whisper")
    p.add_argument("--daemon", action="store_true", help="Run as a background daemon (for AHK UI/hotkeys)")
    p.add_argument(
        "--ipc-dir",
        default=None,
        help="Daemon IPC directory (default: %%TEMP%%\\speech_to_codex_daemon)",
    )
    p.add_argument(
        "--mic-name-pattern",
        default=None,
        help='Daemon microphone name pattern to match (e.g. "麥克風排列 3")',
    )
    p.add_argument(
        "--session-id",
        default=None,
        help="Daemon session id (written to state.json so the launcher can confirm readiness)",
    )
    p.add_argument("--model", default="medium", help="Whisper model size (default: medium)")
    p.add_argument("--language", default=None, help="Language code like zh/en; default auto-detect")
    p.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"], help="Inference device")
    p.add_argument(
        "--compute-type",
        default="auto",
        help="faster-whisper compute_type, e.g. auto/float16/int8/int8_float16",
    )
    p.add_argument("--beam-size", type=int, default=5, help="Beam size for decoding (faster-whisper)")
    p.add_argument("--vad-filter", action="store_true", help="Enable VAD filter (faster-whisper)")
    p.add_argument("--list-devices", action="store_true", help="List audio input devices and exit")
    p.add_argument("--input-device", type=int, default=None, help="sounddevice input device index")
    p.add_argument("--samplerate", type=int, default=16000, help="Recording sample rate")
    p.add_argument("--save-wav", default=None, help="Optional path to save the recorded WAV")
    p.add_argument(
        "--ptt-stdin",
        action="store_true",
        help="Start on 1st stdin line, stop on 2nd stdin line (for hotkey integration)",
    )
    p.add_argument(
        "--ptt-stopfile",
        default=None,
        help="Record immediately and stop when this file appears (for hotkey integration)",
    )
    p.add_argument("--quiet", action="store_true", help="Suppress prompts; stdout is transcript only")
    p.add_argument(
        "--transcript-file",
        default=None,
        help="Write transcript to this file (UTF-8). If set, stdout transcript may be empty.",
    )
    p.add_argument(
        "--error-file",
        default=None,
        help="Write exceptions/tracebacks to this file (UTF-8). Useful for hotkey debugging.",
    )
    return p


def parse_args(argv: list[str]) -> argparse.Namespace:
    return build_parser().parse_args(argv)

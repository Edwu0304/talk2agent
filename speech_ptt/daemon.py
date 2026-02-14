from __future__ import annotations

import json
import os
import sys
import time
import traceback
import hashlib
from dataclasses import dataclass
from pathlib import Path
from threading import Event, Lock, Thread
from typing import Any

import numpy as np

from speech_ptt.device_select import select_input_device_index
from speech_ptt.faster_whisper_transcriber import FasterWhisperTranscriber


def _now_iso() -> str:
    # Avoid bringing in datetime formatting complexity; ISO-ish is good enough for logs/state.
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())


def default_ipc_dir() -> Path:
    tmp = os.environ.get("TEMP") or os.environ.get("TMP") or "."
    return Path(tmp) / "speech_to_codex_daemon"


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def _atomic_write_json(path: Path, obj: Any) -> None:
    _atomic_write_text(path, json.dumps(obj, ensure_ascii=False, separators=(",", ":")))


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        # Be tolerant of UTF-8 BOM (e.g. if a writer uses UTF-8-with-BOM).
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return None
    except Exception:
        return None


@dataclass
class IpcPaths:
    dir: Path

    @property
    def cmd(self) -> Path:
        return self.dir / "cmd.json"

    @property
    def state(self) -> Path:
        return self.dir / "state.json"

    @property
    def result(self) -> Path:
        return self.dir / "result.txt"

    @property
    def error(self) -> Path:
        return self.dir / "error.txt"

    @property
    def wav(self) -> Path:
        return self.dir / "last.wav"


class _RecorderThread:
    def __init__(self, *, sample_rate: int, input_device: int):
        self.sample_rate = int(sample_rate)
        self.input_device = int(input_device)
        self.stop_event = Event()
        self._t: Thread | None = None
        self.audio: np.ndarray = np.zeros((0,), dtype=np.float32)
        self.err: BaseException | None = None

    def start(self) -> None:
        if self._t is not None:
            raise RuntimeError("already started")

        def _run() -> None:
            try:
                self.audio = record_until_event_with_channel_fallback(
                    sample_rate=self.sample_rate,
                    input_device=self.input_device,
                    stop_event=self.stop_event,
                )
            except BaseException as e:  # noqa: BLE001
                self.err = e

        self._t = Thread(target=_run, daemon=True)
        self._t.start()

    def stop_and_join(self, *, timeout_s: float = 10.0) -> None:
        self.stop_event.set()
        if self._t is None:
            return
        self._t.join(timeout=timeout_s)


def record_until_event_with_channel_fallback(*, sample_rate: int, input_device: int, stop_event: Event) -> np.ndarray:
    """
    Record audio until stop_event is set.

    Try mono first; if the device doesn't support mono, fall back to stereo and downmix.
    """
    import sounddevice as sd

    buf: list[np.ndarray] = []
    buf_lock = Lock()

    def _cb_mono(indata, frames, time_info, status):  # noqa: ARG001
        if status:
            pass
        chunk = np.asarray(indata, dtype=np.float32).reshape(-1).copy()
        with buf_lock:
            buf.append(chunk)

    def _cb_stereo(indata, frames, time_info, status):  # noqa: ARG001
        if status:
            pass
        x = np.asarray(indata, dtype=np.float32)
        if x.ndim != 2 or x.shape[1] < 2:
            chunk = x.reshape(-1)
        else:
            chunk = x[:, :2].mean(axis=1)
        chunk = chunk.astype(np.float32, copy=False).reshape(-1).copy()
        with buf_lock:
            buf.append(chunk)

    def _concat() -> np.ndarray:
        with buf_lock:
            if not buf:
                return np.zeros((0,), dtype=np.float32)
            return np.concatenate(buf, axis=0).astype(np.float32, copy=False)

    try:
        with sd.InputStream(
            samplerate=int(sample_rate),
            channels=1,
            dtype="float32",
            device=int(input_device),
            callback=_cb_mono,
        ):
            stop_event.wait()
        return _concat()
    except Exception:
        # Retry with stereo -> downmix.
        buf.clear()
        with sd.InputStream(
            samplerate=int(sample_rate),
            channels=2,
            dtype="float32",
            device=int(input_device),
            callback=_cb_stereo,
        ):
            stop_event.wait()
        return _concat()


class PttDaemon:
    def __init__(
        self,
        *,
        ipc_dir: Path,
        session_id: str | None = None,
        mic_name_pattern: str,
        model: str,
        language: str | None,
        device: str,
        compute_type: str,
        beam_size: int,
        vad_filter: bool,
        sample_rate: int = 16000,
        poll_s: float = 0.05,
    ) -> None:
        self.ipc = IpcPaths(Path(ipc_dir))
        self.poll_s = float(poll_s)
        self.sample_rate = int(sample_rate)
        self.session_id = (session_id or "").strip() or None
        self.mic_name_pattern = mic_name_pattern

        self._transcriber = FasterWhisperTranscriber(
            model_name=model,
            device=device,
            compute_type=compute_type,
            language=language,
            beam_size=int(beam_size),
            vad_filter=bool(vad_filter),
        )

        self._status = "booting"
        self._last_error = ""
        self._cmd_last_id: int = -1
        self._last_result_id: int | None = None
        self._resolved_device_index: int | None = None
        self._resolved_device_name: str | None = None
        self._rec: _RecorderThread | None = None
        self._mutex_handle = None

    def _acquire_single_instance_lock(self) -> bool:
        """
        Ensure exactly one active daemon per IPC dir.

        We intentionally use a Windows named mutex instead of a file lock because
        this daemon can be launched twice (venv pythonw + base pythonw) on some
        setups; file-lock semantics via msvcrt are easy to get wrong.
        """
        if os.name != "nt":
            return True

        try:
            import ctypes
            from ctypes import wintypes

            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            CreateMutexW = kernel32.CreateMutexW
            CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
            CreateMutexW.restype = wintypes.HANDLE
            CloseHandle = kernel32.CloseHandle
            CloseHandle.argtypes = [wintypes.HANDLE]
            CloseHandle.restype = wintypes.BOOL

            # Unique name per IPC dir (stable, ASCII-only).
            tag = str(self.ipc.dir.resolve()).lower().encode("utf-8", errors="ignore")
            digest = hashlib.sha1(tag).hexdigest()  # noqa: S324 (not for security)
            name = f"Local\\SpeechToCodexDaemon_{digest}"

            h = CreateMutexW(None, False, name)
            if not h:
                return False

            ERROR_ALREADY_EXISTS = 183
            if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
                try:
                    CloseHandle(h)
                except Exception:
                    pass
                return False

            self._mutex_handle = h
            return True
        except Exception:
            # If we can't lock for any reason, fail safe by refusing to run.
            return False

    def _release_single_instance_lock(self) -> None:
        if os.name != "nt":
            return
        h = self._mutex_handle
        self._mutex_handle = None
        if not h:
            return
        try:
            import ctypes
            from ctypes import wintypes

            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            CloseHandle = kernel32.CloseHandle
            CloseHandle.argtypes = [wintypes.HANDLE]
            CloseHandle.restype = wintypes.BOOL
            CloseHandle(h)
        except Exception:
            pass

    def _write_state(self) -> None:
        # Keep state.json small and easy to parse from AHK (no embedded newlines).
        # Also include Python runtime info to debug unexpected interpreter/venv behavior on Windows.
        exe = sys.executable
        prefix = getattr(sys, "prefix", "")
        base_prefix = getattr(sys, "base_prefix", "")
        version = sys.version.split()[0]
        ppid = None
        try:
            ppid = os.getppid()
        except Exception:
            ppid = None

        # sys.path can be large; include just the first few entries + any venv-looking entries.
        sp = list(sys.path)
        sp_head = sp[:6]
        sp_venv = [p for p in sp if ".venv" in (p or "").lower()]
        sp_extra = []
        for p in sp_venv:
            if p not in sp_head:
                sp_extra.append(p)
            if len(sp_extra) >= 6:
                break

        _atomic_write_json(
            self.ipc.state,
            {
                "session_id": self.session_id,
                "daemon_pid": os.getpid(),
                "daemon_ppid": ppid,
                "python_executable": exe,
                "python_prefix": prefix,
                "python_base_prefix": base_prefix,
                "python_version": version,
                "python_argv0": sys.argv[0] if sys.argv else "",
                "python_path_head": sp_head,
                "python_path_count": len(sp),
                "status": self._status,
                "mic_pattern": self.mic_name_pattern,
                "mic_device_index": self._resolved_device_index,
                "mic_device_name": self._resolved_device_name,
                "last_cmd_id": self._cmd_last_id,
                "last_result_id": self._last_result_id,
                "last_error": self._last_error,
                "last_update": _now_iso(),
            },
        )

    def _set_error(self, msg: str) -> None:
        # Keep state.json small and easy to parse from AHK (no embedded newlines).
        first_line = (msg or "").strip().splitlines()[0] if msg else ""
        self._last_error = first_line
        self._status = "error"
        _atomic_write_text(self.ipc.error, msg + "\n")
        # Keep last_result_id as-is; AHK will treat non-empty error.txt as terminal.
        self._write_state()

    def _clear_error(self) -> None:
        self._last_error = ""
        try:
            _atomic_write_text(self.ipc.error, "")
        except Exception:
            pass

    def _resolve_device(self) -> None:
        import sounddevice as sd

        devs = list(sd.query_devices())
        idx = select_input_device_index(devs, name_pattern=self.mic_name_pattern)
        dev = sd.query_devices(idx)
        self._resolved_device_index = int(idx)
        self._resolved_device_name = str(dev.get("name", f"device-{idx}"))

    def _handle_start(self, *, cmd_id: int) -> None:
        if self._resolved_device_index is None:
            self._resolve_device()

        if self._rec is not None:
            return

        self._clear_error()
        self._status = "recording"
        self._write_state()

        # Clear outputs for this run.
        try:
            _atomic_write_text(self.ipc.result, "")
            _atomic_write_text(self.ipc.error, "")
        except Exception:
            pass
        try:
            if self.ipc.wav.exists():
                self.ipc.wav.unlink()
        except Exception:
            pass

        self._rec = _RecorderThread(sample_rate=self.sample_rate, input_device=int(self._resolved_device_index))
        self._rec.start()

    def _handle_stop(self, *, cmd_id: int) -> None:
        # Always ACK stop so the client can stop waiting even if we never started recording.
        if self._rec is None:
            try:
                _atomic_write_text(self.ipc.result, "")
            except Exception:
                pass
            self._last_result_id = int(cmd_id)
            self._status = "idle"
            self._write_state()
            return

        self._status = "transcribing"
        self._write_state()

        rec = self._rec
        self._rec = None
        rec.stop_and_join(timeout_s=10.0)
        if rec.err is not None:
            raise rec.err

        audio = rec.audio
        from speech_ptt.audio import save_wav

        save_wav(audio, int(self.sample_rate), self.ipc.wav)
        if audio.size == 0:
            _atomic_write_text(self.ipc.result, "")
            self._last_result_id = int(cmd_id)
            self._status = "idle"
            self._write_state()
            return

        # First transcription will load the model; keep it warm afterwards.
        text = self._transcriber.transcribe_audio(audio, int(self.sample_rate))
        _atomic_write_text(self.ipc.result, text)
        self._last_result_id = int(cmd_id)
        self._status = "idle"
        self._write_state()

    def _handle_quit(self, *, cmd_id: int) -> None:
        self._status = "exiting"
        self._last_result_id = int(cmd_id)
        self._write_state()
        # Best-effort stop recording.
        if self._rec is not None:
            try:
                self._rec.stop_and_join(timeout_s=2.0)
            except Exception:
                pass
        raise SystemExit(0)

    def _read_new_cmd(self) -> dict[str, Any] | None:
        obj = _read_json(self.ipc.cmd)
        if not obj:
            return None
        try:
            cid = int(obj.get("id", -1))
        except Exception:
            cid = -1
        if cid <= self._cmd_last_id:
            return None
        self._cmd_last_id = cid
        return obj

    def run_forever(self) -> int:
        self.ipc.dir.mkdir(parents=True, exist_ok=True)

        # Ensure only one daemon instance is active per IPC dir.
        # Without this, some Windows setups can launch two pythonw.exe processes
        # (venv + base) that fight over state/result/error and confuse AHK.
        if not self._acquire_single_instance_lock():
            return 0

        _atomic_write_text(self.ipc.result, "")
        _atomic_write_text(self.ipc.error, "")

        self._status = "starting"
        self._write_state()

        # Resolve mic at startup so we fail fast with a useful error.
        try:
            self._resolve_device()
        except BaseException:  # noqa: BLE001
            self._set_error(traceback.format_exc().strip())
            # Stay alive so UI can show the error; user can F9 quit or fix config and restart.
            self._status = "idle"
            self._write_state()

        # Warm up model so first stop->transcribe is faster.
        try:
            self._status = "warming"
            self._write_state()
            self._transcriber.warmup()
        except BaseException:  # noqa: BLE001
            self._set_error(traceback.format_exc().strip())

        self._status = "idle"
        self._write_state()

        while True:
            try:
                cmd = self._read_new_cmd()
                if cmd:
                    cmd_id = int(cmd.get("id", self._cmd_last_id))
                    c = str(cmd.get("cmd", "")).lower()
                    if c == "start":
                        self._handle_start(cmd_id=cmd_id)
                    elif c == "stop":
                        self._handle_stop(cmd_id=cmd_id)
                    elif c == "quit":
                        self._handle_quit(cmd_id=cmd_id)
            except SystemExit:
                raise
            except BaseException:  # noqa: BLE001
                self._set_error(traceback.format_exc().strip())
                # After an error, return to idle so user can retry.
                self._status = "idle"
                self._write_state()

            time.sleep(self.poll_s)
        # Unreachable, but keep for completeness.
        # return 0

    def __del__(self) -> None:
        # Best-effort release. Normal shutdown paths rely on process exit.
        try:
            self._release_single_instance_lock()
        except Exception:
            pass


def main(argv: list[str] | None = None) -> int:
    # This module is run via speech_ptt/main.py in normal usage.
    print("Use -m speech_ptt --daemon ...", file=sys.stderr)
    return 2

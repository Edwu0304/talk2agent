# SpeechToChat Hotkey To Codex CLI Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Press a global hotkey to start recording, press again to stop, transcribe offline with `faster-whisper`, then paste + send the transcript into the same CMD window running Codex CLI.

**Architecture:** Add a non-interactive stdin-driven PTT mode to the existing Python tool so AutoHotkey can control it. Implement an AHK toggle script that (1) captures the active CMD window handle on start, (2) starts the Python process hidden and signals start/stop via stdin, (3) reads transcript from stdout, (4) activates the captured window, then sends `Ctrl+V` + `Enter`. Add safety: if the captured window is gone, only copy to clipboard.

**Tech Stack:** Python 3.12 (`sounddevice`, `faster-whisper`), AutoHotkey v2, Windows CMD host window control via AHK.

---

### Task 1: Add Stdin-Driven PTT Mode (Machine Output)

**Files:**
- Modify: `SpeechToChat/speech_ptt/cli.py`
- Modify: `SpeechToChat/speech_ptt/main.py`
- Create: `SpeechToChat/speech_ptt/ptt_stdin.py`
- Test: `SpeechToChat/speech_ptt/tests/test_cli_defaults.py`

**Step 1: Write failing test**

Add a test that asserts new CLI flags exist with correct defaults:

```python
def test_cli_supports_ptt_stdin_and_quiet():
    from speech_ptt.cli import parse_args
    args = parse_args(["--ptt-stdin", "--quiet"])
    assert args.ptt_stdin is True
    assert args.quiet is True
```

**Step 2: Run test to verify it fails**

Run: `D:\repo\Others\.venv\Scripts\python -m pytest -q`

Expected: FAIL because args/flags missing.

**Step 3: Write minimal implementation**

In `SpeechToChat/speech_ptt/cli.py` add:
- `--ptt-stdin` (bool): enable stdin-controlled start/stop
- `--quiet` (bool): suppress prompts; stdout only transcript

Create `SpeechToChat/speech_ptt/ptt_stdin.py`:

```python
from __future__ import annotations
import sys
from pathlib import Path
from speech_ptt.audio import SoundDeviceRecorder, save_wav
from speech_ptt.faster_whisper_transcriber import FasterWhisperTranscriber

def run_ptt_stdin(*, recorder: SoundDeviceRecorder, transcriber: FasterWhisperTranscriber, samplerate: int, save_wav_path: Path | None, quiet: bool) -> str:
    # Read one line => start. Read second line => stop + transcribe.
    sys.stdin.readline()
    audio = recorder.record_until_enter()  # or a new recorder API that stops on external signal
    # NOTE: we'll need to refactor recorder to support external stop, see Task 2.
    ...
```

Then wire `SpeechToChat/speech_ptt/main.py`:
- If `--ptt-stdin` is set: do not call `input()` in main. Use stdin flow and print only transcript to stdout when `--quiet`.
- Print prompts to stderr when not quiet to avoid contaminating stdout.

**Step 4: Run test to verify it passes**

Run: `D:\repo\Others\.venv\Scripts\python -m pytest -q`

Expected: PASS.

**Step 5: Commit**

```bash
git add SpeechToChat/speech_ptt/cli.py SpeechToChat/speech_ptt/main.py SpeechToChat/speech_ptt/ptt_stdin.py SpeechToChat/speech_ptt/tests/test_cli_defaults.py
git commit -m "feat: add stdin-driven ptt mode and quiet output"
```

---

### Task 2: Refactor Recorder To Support External Stop

**Files:**
- Modify: `SpeechToChat/speech_ptt/audio.py`
- Create: `SpeechToChat/speech_ptt/recording.py`
- Test: `SpeechToChat/speech_ptt/tests/test_recording_stop.py`

**Step 1: Write failing test**

Define an API like `RecorderSession` with `start()` and `stop()` to decouple stop signal from `input()`:

```python
def test_recorder_session_collects_audio_and_stops():
    from speech_ptt.recording import InMemoryAudioBuffer
    buf = InMemoryAudioBuffer()
    buf.push([0.0, 0.1])
    buf.push([0.2])
    out = buf.concat()
    assert out.tolist() == [0.0, 0.1, 0.2]
```

**Step 2: Run test to verify it fails**

Run: `D:\repo\Others\.venv\Scripts\python -m pytest -q`

Expected: FAIL because module missing.

**Step 3: Write minimal implementation**

Create `SpeechToChat/speech_ptt/recording.py` with:
- `InMemoryAudioBuffer` (unit-testable)
- `SoundDeviceRecorderSession` that starts an `sd.InputStream`, buffers chunks, and stops when `.stop()` called.

Update `SpeechToChat/speech_ptt/audio.py`:
- Keep `list_input_devices`, wav helpers.
- Replace `record_until_enter()` with a session-based recorder suitable for AHK controlled stdin mode.

**Step 4: Run test to verify it passes**

Run: `D:\repo\Others\.venv\Scripts\python -m pytest -q`

Expected: PASS.

**Step 5: Commit**

```bash
git add SpeechToChat/speech_ptt/audio.py SpeechToChat/speech_ptt/recording.py SpeechToChat/speech_ptt/tests/test_recording_stop.py
git commit -m "refactor: add session-based recorder for external stop"
```

---

### Task 3: Implement `--ptt-stdin` End-to-End

**Files:**
- Modify: `SpeechToChat/speech_ptt/ptt_stdin.py`
- Modify: `SpeechToChat/speech_ptt/main.py`

**Step 1: Write failing test**

Add a unit test around the control flow using stubs:

```python
def test_ptt_stdin_runs_start_then_stop_and_returns_text(monkeypatch):
    from speech_ptt.ptt_stdin import run_ptt_stdin
    class Rec: ...
    class Tr: ...
    ...
```

**Step 2: Run test to verify it fails**

Run: `D:\repo\Others\.venv\Scripts\python -m pytest -q`

Expected: FAIL.

**Step 3: Write minimal implementation**

Implement:
- `run_ptt_stdin()` reads two lines from stdin
- starts recording session after line 1
- stops session on line 2
- transcribes audio
- if `save_wav_path` set, write it
- return transcript (stdout printing handled by main)

**Step 4: Run test to verify it passes**

Run: `D:\repo\Others\.venv\Scripts\python -m pytest -q`

Expected: PASS.

**Step 5: Commit**

```bash
git add SpeechToChat/speech_ptt/ptt_stdin.py SpeechToChat/speech_ptt/main.py
git commit -m "feat: implement stdin-driven start/stop transcription flow"
```

---

### Task 4: AutoHotkey v2 Toggle Script (Capture CMD HWND, Paste, Send)

**Files:**
- Create: `SpeechToChat/speech_to_codex.ahk`
- Modify: `SpeechToChat/README.md`

**Step 1: Create AHK script**

Implement global hotkey (example `F9`):
- On first press: store `hwnd := WinGetID("A")`; start hidden process; write newline to stdin.
- On second press: write newline; wait for process to exit; read stdout transcript; set clipboard; activate `hwnd`; send `^v{Enter}`.
- Safety: if `WinExist("ahk_id " hwnd)` false at send time, only set clipboard.

Prefer using `Run` with pipes via `ComObject("WScript.Shell").Exec()` (gives access to StdIn/StdOut) so we can write to stdin and read output.

**Step 2: Document usage**

Update `SpeechToChat/README.md`:
- install AutoHotkey v2
- run `speech_to_codex.ahk`
- click into CMD window where Codex is running
- press hotkey twice (start/stop)

**Step 3: Manual smoke test**

1. Start Codex CLI in a CMD window.
2. Click cursor into input.
3. Press `F9` to start; speak; press `F9` to stop.
4. Verify text appears and sends.

**Step 4: Commit**

```bash
git add SpeechToChat/speech_to_codex.ahk SpeechToChat/README.md
git commit -m "feat: ahk hotkey to transcribe and send into codex cmd"
```


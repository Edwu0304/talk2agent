# Lazy-Load Faster-Whisper Model Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Make push-to-talk recording start immediately by avoiding faster-whisper model load before recording starts.

**Architecture:** Change `speech_ptt.FasterWhisperTranscriber` to lazy-load `faster_whisper.WhisperModel` on first successful `transcribe_audio()` call (and only once). Ensure input validation happens before model load so invalid audio fails fast without downloading/loading any model.

**Tech Stack:** Python 3.12, `faster-whisper` (CTranslate2), `torch`, `pytest`.

---

### Task 1: Add Failing Tests For Lazy Loading

**Files:**
- Create: `speech_ptt/tests/test_faster_whisper_transcriber_lazy_load.py`
- Modify: `speech_ptt/faster_whisper_transcriber.py` (later tasks)

**Step 1: Write the failing tests**

```python
import numpy as np
from unittest import mock


def test_init_does_not_construct_whisper_model():
    import faster_whisper
    from speech_ptt.faster_whisper_transcriber import FasterWhisperTranscriber

    with mock.patch.object(faster_whisper, "WhisperModel", side_effect=AssertionError("should not construct")):
        FasterWhisperTranscriber(model_name="medium", device="cpu", compute_type="int8")


def test_invalid_samplerate_does_not_construct_whisper_model():
    import faster_whisper
    from speech_ptt.faster_whisper_transcriber import FasterWhisperTranscriber

    t = FasterWhisperTranscriber(model_name="medium", device="cpu", compute_type="int8")
    audio = np.zeros((16000,), dtype=np.float32)

    with mock.patch.object(faster_whisper, "WhisperModel", side_effect=AssertionError("should not construct")):
        try:
            t.transcribe_audio(audio, 8000)
        except ValueError:
            pass
        else:
            raise AssertionError("expected ValueError")


def test_transcribe_constructs_model_once_and_formats_text():
    import faster_whisper
    from speech_ptt.faster_whisper_transcriber import FasterWhisperTranscriber

    class Seg:
        def __init__(self, text: str):
            self.text = text

    class DummyModel:
        def __init__(self, *args, **kwargs):
            pass

        def transcribe(self, audio, language=None, beam_size=5, vad_filter=False):
            return [Seg("hi "), Seg("there")], None

    audio = np.zeros((16000,), dtype=np.float32)
    t = FasterWhisperTranscriber(model_name="medium", device="cpu", compute_type="int8")

    with mock.patch.object(faster_whisper, "WhisperModel", side_effect=lambda *a, **k: DummyModel()) as ctor:
        assert t.transcribe_audio(audio, 16000) == "hi there"
        assert t.transcribe_audio(audio, 16000) == "hi there"
        assert ctor.call_count == 1
```

**Step 2: Run tests to verify they fail**

Run: `pytest -q speech_ptt/tests/test_faster_whisper_transcriber_lazy_load.py`

Expected: FAIL because current `FasterWhisperTranscriber.__post_init__` constructs `WhisperModel` at init time.

---

### Task 2: Implement Lazy Loading In `FasterWhisperTranscriber`

**Files:**
- Modify: `speech_ptt/faster_whisper_transcriber.py`
- Test: `speech_ptt/tests/test_faster_whisper_transcriber_lazy_load.py`

**Step 1: Minimal implementation**

- Remove eager model construction from `__post_init__`.
- Add `_model: WhisperModel | None` field and a private `_ensure_model()` method.
- Make `transcribe_audio()` validate `sample_rate` and audio shape before calling `_ensure_model()`.
- Ensure `_ensure_model()` constructs the model only once (use a lock).

**Step 2: Run tests to verify they pass**

Run: `pytest -q speech_ptt/tests/test_faster_whisper_transcriber_lazy_load.py`

Expected: PASS.

---

### Task 3: Regression Check

**Files:**
- (none)

**Step 1: Run full test suite**

Run: `pytest -q`

Expected: PASS.

---

### Task 4: Optional Manual Verification (Hotkey Flow)

**Files:**
- (none)

**Step 1: Validate recording starts immediately**

1. Start `speech_to_codex.ahk`
2. Focus the terminal
3. Press `F9` to start recording and speak immediately
4. Press `F9` again to stop and wait for transcript to paste/send

Expected: WAV duration should reflect the time you spoke, not ~0.04s, and transcript should not be systematically empty due to pre-record load.


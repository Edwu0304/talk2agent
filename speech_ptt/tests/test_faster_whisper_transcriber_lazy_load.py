import numpy as np
from unittest import mock


def test_init_does_not_construct_whisper_model():
    import faster_whisper

    from speech_ptt.faster_whisper_transcriber import FasterWhisperTranscriber

    with mock.patch.object(
        faster_whisper,
        "WhisperModel",
        side_effect=AssertionError("should not construct WhisperModel during init"),
    ):
        FasterWhisperTranscriber(model_name="medium", device="cpu", compute_type="int8")


def test_invalid_samplerate_does_not_construct_whisper_model():
    import faster_whisper

    from speech_ptt.faster_whisper_transcriber import FasterWhisperTranscriber

    t = FasterWhisperTranscriber(model_name="medium", device="cpu", compute_type="int8")
    audio = np.zeros((16000,), dtype=np.float32)

    with mock.patch.object(
        faster_whisper,
        "WhisperModel",
        side_effect=AssertionError("should not construct WhisperModel on invalid input"),
    ):
        try:
            t.transcribe_audio(audio, 8000)
        except ValueError:
            pass
        else:
            raise AssertionError("expected ValueError for non-16k sample_rate")


def test_transcribe_constructs_model_once_and_formats_text():
    import faster_whisper

    from speech_ptt.faster_whisper_transcriber import FasterWhisperTranscriber

    class Seg:
        def __init__(self, text: str):
            self.text = text

    class DummyModel:
        def transcribe(self, audio, language=None, beam_size=5, vad_filter=False):  # noqa: ARG002
            return [Seg("hi "), Seg("there")], None

    audio = np.zeros((16000,), dtype=np.float32)
    t = FasterWhisperTranscriber(model_name="medium", device="cpu", compute_type="int8")

    with mock.patch.object(
        faster_whisper,
        "WhisperModel",
        side_effect=lambda *a, **k: DummyModel(),  # noqa: ARG005
    ) as ctor:
        # Daemon mode will warm up at startup; this must still only construct once.
        t.warmup()
        assert t.transcribe_audio(audio, 16000) == "hi there"
        assert t.transcribe_audio(audio, 16000) == "hi there"
        assert ctor.call_count == 1

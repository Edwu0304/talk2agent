def test_run_ptt_stdin_reads_two_lines_and_returns_transcript():
    import io
    import numpy as np

    from speech_ptt.ptt_stdin import run_ptt_stdin

    stdin = io.StringIO("\n\n")

    def record_fn(stop_event):  # noqa: ARG001
        # non-silent audio to avoid no-speech guard
        return np.full((16000,), 0.01, dtype=np.float32)

    def transcribe_fn(audio, sr):
        assert audio.shape == (16000,)
        assert sr == 16000
        return "hi"

    out = run_ptt_stdin(
        stdin=stdin,
        record_fn=record_fn,
        transcribe_fn=transcribe_fn,
        samplerate=16000,
        save_wav_path=None,
    )

    assert out == "hi"

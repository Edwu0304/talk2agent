def test_run_ptt_stopfile_waits_for_flag_then_returns_transcript(tmp_path):
    import numpy as np

    from speech_ptt.ptt_stopfile import run_ptt_stopfile

    stopfile = tmp_path / "stop.flag"

    calls = {"n": 0}

    def record_fn(stop_event):
        # simulate recording that returns once stop_event is set
        import time

        while not stop_event.is_set():
            time.sleep(0.01)
        calls["n"] += 1
        return np.full((16000,), 0.01, dtype=np.float32)

    def transcribe_fn(audio, sr):
        assert sr == 16000
        assert audio.shape == (16000,)
        return "hi"

    # Create stopfile immediately (so we don't block the test)
    stopfile.write_text("1", encoding="utf-8")

    out = run_ptt_stopfile(
        stopfile=stopfile,
        record_fn=record_fn,
        transcribe_fn=transcribe_fn,
        samplerate=16000,
        save_wav_path=None,
    )
    assert out == "hi"
    assert calls["n"] == 1


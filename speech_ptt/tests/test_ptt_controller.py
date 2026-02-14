def test_run_once_calls_transcriber_and_returns_text(tmp_path):
    from speech_ptt.ptt import run_once

    class Recorder:
        def record_wav(self, wav_path):
            # Produce a minimal WAV header + silence would be more correct, but the
            # transcriber stub doesn't read the file in this test.
            wav_path.write_bytes(b"RIFF....WAVEfmt ")

    class Transcriber:
        def transcribe_wav(self, wav_path):
            assert wav_path.exists()
            return "hi"

    out = run_once(
        recorder=Recorder(),
        transcriber=Transcriber(),
        wav_path=tmp_path / "audio.wav",
    )
    assert out == "hi"


def test_in_memory_audio_buffer_concatenates_in_order():
    import numpy as np

    from speech_ptt.recording import InMemoryAudioBuffer

    buf = InMemoryAudioBuffer()
    buf.push(np.array([0.0, 0.1], dtype=np.float32))
    buf.push(np.array([0.2], dtype=np.float32))
    out = buf.concat()
    assert out.dtype == np.float32
    assert np.allclose(out, np.array([0.0, 0.1, 0.2], dtype=np.float32))

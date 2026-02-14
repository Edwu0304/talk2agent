import pytest


def test_format_segments_concatenates_text_in_order():
    # segments are shaped like faster-whisper results: objects with a .text attribute
    class Seg:
        def __init__(self, text: str):
            self.text = text

    from speech_ptt.transcript import format_segments

    out = format_segments([Seg(" hello"), Seg(" world")])
    assert out == "hello world"


def test_format_segments_handles_empty_segments():
    from speech_ptt.transcript import format_segments

    assert format_segments([]) == ""


def test_format_segments_rejects_none_text():
    class Seg:
        text = None

    from speech_ptt.transcript import format_segments

    with pytest.raises(TypeError):
        format_segments([Seg()])


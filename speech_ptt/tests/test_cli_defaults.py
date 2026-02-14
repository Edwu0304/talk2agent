def test_default_model_is_medium():
    from speech_ptt.cli import parse_args

    args = parse_args([])
    assert args.model == "medium"


def test_cli_supports_ptt_stdin_and_quiet():
    from speech_ptt.cli import parse_args

    args = parse_args(
        [
            "--ptt-stdin",
            "--quiet",
            "--transcript-file",
            "x.txt",
            "--error-file",
            "e.txt",
            "--ptt-stopfile",
            "stop.flag",
        ]
    )
    assert args.ptt_stdin is True
    assert args.quiet is True
    assert args.transcript_file == "x.txt"
    assert args.error_file == "e.txt"
    assert args.ptt_stopfile == "stop.flag"

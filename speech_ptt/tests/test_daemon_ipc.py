import json
from pathlib import Path


def test_daemon_writes_state_and_handles_quit(tmp_path: Path):
    from speech_ptt.daemon import PttDaemon

    ipc = tmp_path / "ipc"
    d = PttDaemon(
        ipc_dir=ipc,
        mic_name_pattern="Mic",
        model="medium",
        language="zh",
        device="cpu",
        compute_type="int8",
        beam_size=5,
        vad_filter=False,
    )

    # Force a minimal state write.
    d._status = "idle"  # noqa: SLF001
    d._write_state()  # noqa: SLF001
    state = json.loads((ipc / "state.json").read_text(encoding="utf-8"))
    assert state["status"] == "idle"

    # Quit should set exiting and raise SystemExit.
    (ipc / "cmd.json").write_text(json.dumps({"id": 1, "cmd": "quit"}), encoding="utf-8")
    try:
        d._handle_quit(cmd_id=1)  # noqa: SLF001
    except SystemExit:
        pass
    else:
        raise AssertionError("expected SystemExit")

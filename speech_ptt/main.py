from __future__ import annotations

import sys
from pathlib import Path

from speech_ptt.audio import SoundDeviceRecorder, list_input_devices, save_wav
from speech_ptt.cli import parse_args
from speech_ptt.daemon import PttDaemon, default_ipc_dir
from speech_ptt.faster_whisper_transcriber import FasterWhisperTranscriber
from speech_ptt.ptt_stdin import run_ptt_stdin
from speech_ptt.ptt_stopfile import run_ptt_stopfile
from speech_ptt.recording import record_until_event


def _write_text_utf8(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)

    if args.daemon:
        ipc_dir = Path(args.ipc_dir) if args.ipc_dir else default_ipc_dir()
        mic_pat = str(args.mic_name_pattern or "").strip()
        if not mic_pat:
            print("Missing --mic-name-pattern for --daemon (example: --mic-name-pattern \"麥克風排列 3\")")
            return 2
        d = PttDaemon(
            ipc_dir=ipc_dir,
            session_id=getattr(args, "session_id", None),
            mic_name_pattern=mic_pat,
            model=args.model,
            language=args.language,
            device=args.device,
            compute_type=args.compute_type,
            beam_size=args.beam_size,
            vad_filter=args.vad_filter,
            sample_rate=int(args.samplerate),
        )
        return d.run_forever()

    # Avoid stale files in hotkey integration mode.
    if args.error_file:
        _write_text_utf8(Path(args.error_file), "")
    if args.transcript_file:
        _write_text_utf8(Path(args.transcript_file), "")

    if args.list_devices:
        for d in list_input_devices():
            print(f"{d.index}: {d.name}")
        return 0

    sr = int(args.samplerate)
    if sr != 16000:
        print("Only 16000 Hz is supported right now. Use --samplerate 16000.")
        return 2

    recorder = SoundDeviceRecorder(sample_rate=sr, input_device=args.input_device)
    transcriber = FasterWhisperTranscriber(
        model_name=args.model,
        device=args.device,
        compute_type=args.compute_type,
        language=args.language,
        beam_size=args.beam_size,
        vad_filter=args.vad_filter,
    )

    if args.ptt_stopfile:
        text = run_ptt_stopfile(
            stopfile=Path(args.ptt_stopfile),
            record_fn=lambda stop_event: record_until_event(
                sample_rate=sr,
                input_device=args.input_device,
                stop_event=stop_event,
            ),
            transcribe_fn=transcriber.transcribe_audio,
            samplerate=sr,
            save_wav_path=Path(args.save_wav) if args.save_wav else None,
        )
        if args.transcript_file:
            _write_text_utf8(Path(args.transcript_file), text)
        else:
            if text:
                print(text)
        return 0

    if args.ptt_stdin:
        text = run_ptt_stdin(
            stdin=sys.stdin,
            record_fn=lambda stop_event: record_until_event(
                sample_rate=sr,
                input_device=args.input_device,
                stop_event=stop_event,
            ),
            transcribe_fn=transcriber.transcribe_audio,
            samplerate=sr,
            save_wav_path=Path(args.save_wav) if args.save_wav else None,
        )
        if args.transcript_file:
            _write_text_utf8(Path(args.transcript_file), text)
        else:
            # For hotkey integration, stdout should be transcript only.
            if text:
                print(text)
        return 0

    if not args.quiet:
        print("Press Enter to START recording.")
    input()
    if not args.quiet:
        print("Recording... Press Enter to STOP.")
    audio = recorder.record_until_enter()

    if args.save_wav:
        save_wav(audio, sr, Path(args.save_wav))

    if audio.size == 0:
        print("(no audio)")
        return 0

    text = transcriber.transcribe_audio(audio, sr)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

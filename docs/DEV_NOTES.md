# Dev Notes

This file contains implementation notes and debugging tips for contributors.

## Architecture Overview

- Python package: `speech_ptt/`
  - `-m speech_ptt`: manual dictation and CLI utilities
  - `-m speech_ptt --daemon`: background daemon mode used by AutoHotkey
- AutoHotkey v2 script: `speech_to_codex.ahk`
  - Provides global hotkeys and a tiny UI
  - Writes commands to a temp IPC directory and pastes results back into the active terminal

## IPC Directory

Default: `%TEMP%\\speech_to_codex_daemon`

Files:
- `cmd.json`: last command written by AHK (`start`/`stop`/`quit`)
- `state.json`: daemon status, resolved mic info, last processed command ids
- `result.txt`: last transcript (UTF-8)
- `error.txt`: last traceback (UTF-8)
- `last.wav`: last recorded audio

## Common Debug Flow

When "nothing happens" after `F10` stop:
- Check `last.wav` exists and is non-trivial size
  - If missing or tiny: recording never started or mic selection failed
- Check `error.txt` for a traceback
- Check `state.json` for:
  - `status`
  - `last_cmd_id`
  - `last_result_id`

When UI shows garbled mic names:
- The daemon writes UTF-8 JSON. Some shells display non-ASCII poorly.
- Use Python to read/print values if needed.

## Known Limitations

- Recording assumes 16kHz for now. Some devices only support 44.1k/48k and will fail.
- IPC currently uses a single `cmd.json` that gets overwritten; a queue would be more robust.


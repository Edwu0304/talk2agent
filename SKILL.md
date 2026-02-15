---
name: speech-to-chat
description: Use when setting up, operating, or debugging the SpeechToChat Windows offline push-to-talk dictation tool (AutoHotkey v2 hotkeys/UI + Python daemon + faster-whisper), including mic selection, venv setup, and CUDA runtime DLL issues.
---

# SpeechToChat (Offline Push-to-Talk Dictation)

## Quick Start (Windows)
1. Ensure Python venv exists at `D:\repo\Others\SpeechToChat\.venv`.
1. Run the AutoHotkey v2 script `D:\repo\Others\SpeechToChat\speech_to_codex.ahk`.
1. Press `F9` to start/stop the daemon and open/close the mini window.
1. Press `F10` (or `Ctrl+Alt+Space`) to start recording; press again to stop and paste the transcript into the last active terminal.

## Verify Mic + Device Selection
- List input devices:
```powershell
cd D:\repo\Others\SpeechToChat
.\run.ps1 --list-devices
```
- The AHK script selects the mic by name pattern (device indices can change). Update `MicNamePattern` in `D:\repo\Others\SpeechToChat\speech_to_codex.ahk` to match your laptop's built-in mic name.

## Useful Paths (Debugging)
- IPC dir: `%TEMP%\speech_to_codex_daemon`
- Status/state: `%TEMP%\speech_to_codex_daemon\state.json`
- Transcript: `%TEMP%\speech_to_codex_daemon\result.txt`
- Errors: `%TEMP%\speech_to_codex_daemon\error.txt`
- Last WAV: `%TEMP%\speech_to_codex_daemon\last.wav`
- AHK log: `D:\repo\Others\SpeechToChat\speech_to_codex.log`

## Common Failures
- Hotkeys do nothing:
  - Confirm AutoHotkey v2 is running and `speech_to_codex.ahk` is loaded.
  - Some apps intercept `F10`; use `Ctrl+Alt+Space`.
- Daemon never becomes ready after `F9`:
  - Check `state.json` and `error.txt`.
  - If a stale daemon exists, press `F9` to stop, then `F9` again to start.
- GPU/CUDA DLL missing (e.g. `cublas64_12.dll`):
  - Prefer `Device := "auto"` or `Device := "cpu"` in `speech_to_codex.ahk` to force CPU if CUDA runtime isn't available.

## Run Without AutoHotkey (CLI)
Record once and print transcript:
```powershell
cd D:\repo\Others\SpeechToChat
.\run.ps1 --device auto --model medium
```


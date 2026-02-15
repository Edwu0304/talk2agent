# SpeechToChat

English | [繁體中文](README.zh-TW.md)

Offline push-to-talk speech-to-text (Whisper via `faster-whisper`/CTranslate2) on Windows.

This repo supports:
- Manual dictation from PowerShell (`run.ps1`)
- Background daemon + mini UI + global hotkeys (AutoHotkey v2) that pastes the transcript back into your active terminal

## Requirements

- Windows 10/11
- Python 3.12+
- (Optional) NVIDIA GPU for `--device cuda`
- (Optional) AutoHotkey v2 for hotkeys/mini UI

## Why `.venv` (One Project = One venv)

This project depends on native + ML packages (`sounddevice`, `faster-whisper`, `ctranslate2`, optional CUDA runtime wheels).
Keeping a project-local virtualenv avoids dependency conflicts across projects and keeps your system Python clean.

## Setup

```powershell
# from the repo root
cd path\to\SpeechToChat

# create venv
python -m venv .venv

# install deps
.\.venv\Scripts\python.exe -m pip install -U pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# (optional) tests
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

For fully pinned versions, see `requirements-freeze.txt`.

## Manual Dictation (No Hotkey)

```powershell
cd path\to\SpeechToChat

# list microphones
.\run.ps1 --list-devices

# transcribe one segment (Enter to start, Enter to stop)
.\run.ps1 --device cuda --model medium --language zh --input-device 22
```

## Hotkey Mode (Daemon + Mini UI + Paste Into Terminal)

This mode runs:
- A Python daemon (no console window) that keeps the model loaded
- An AutoHotkey v2 script with a small window (Start/Stop button) and hotkeys

### Configure

Open `speech_to_chat.ahk` and set:
- `MicNamePattern` to match your laptop mic name (use `.\run.ps1 --list-devices` to find it)
- `Device` to `cpu` or `cuda`
- `Model` to `medium` (default)

### Use

1. Install AutoHotkey v2.
2. Run `speech_to_chat.ahk` (double-click).
3. Click into the terminal where you want the text to be pasted.
4. Press `F9` to start the daemon and open the mini window.
5. Press `F10` to start recording, press `F10` again to stop and paste/send.
   - The mini window button is equivalent to `F10`.
   - Fallback hotkey: `Ctrl+Alt+Space` (useful if another app intercepts `F10`)
6. Exit: press `F9` again, or click the window `X`.

Notes:
- Device indices can change on Windows, so the daemon selects the mic by name pattern.
- If nothing is pasted, the fastest check is whether `last.wav` was created (see below).

## Troubleshooting

Daemon IPC directory:
- `%TEMP%\speech_to_chat_daemon`

Useful files:
- `state.json`: daemon state + resolved mic
- `error.txt`: last traceback (UTF-8)
- `result.txt`: last transcript (UTF-8)
- `last.wav`: last recorded audio (listen to confirm the mic actually captured sound)

AHK log:
- `speech_to_chat.log` (ignored by git)

Encoding note:
- `result.txt` is UTF-8. Some terminals may display it as mojibake; verify with Python if needed.

## GPU / CUDA Notes

- `faster-whisper` uses CTranslate2 (not PyTorch inference).
- If CUDA runtime DLLs are missing, the daemon may fail on GPU. This repo includes best-effort CUDA DLL discovery and can fall back to CPU for the common `cublas64_12.dll` issue.
- If you hit `cublas64_12.dll is not found`, one working fix is installing CUDA runtime wheels into the project venv:

```powershell
.\.venv\Scripts\python.exe -m pip install "cuda-toolkit[cublas,cudart,nvjitlink]==12.4.1"
```

## Roadmap

Planned improvements (in order):
- Record at the device's native sample rate and resample to 16k
- Replace `cmd.json` overwrite IPC with a command queue (no races / no lost commands)
- Better error visibility + automatic CPU fallback messaging in the mini UI
- More robust paste strategies for different terminals (Windows Terminal, conhost, etc.)

## Development

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -U pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

When filing GitHub issues, do not include secrets (API keys, tokens, passwords).

## License

GPL-3.0-only. See `LICENSE`.

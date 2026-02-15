# SpeechToChat

[English](README.md) | 繁體中文

Windows 上的離線按鍵錄音語音轉文字（Whisper via `faster-whisper`/CTranslate2）。

這個 repo 支援：
- 用 PowerShell 手動錄音轉文字（`run.ps1`）
- 常駐 daemon + 小視窗 + 全域熱鍵（AutoHotkey v2），把轉寫結果貼回你正在使用的終端機

## 需求

- Windows 10/11
- Python 3.12+
-（選用）NVIDIA GPU（搭配 `--device cuda`）
-（選用）AutoHotkey v2（熱鍵/小視窗）

## 為什麼要用 `.venv`（一個專案一個 venv）

這個專案依賴包含原生元件與 ML 套件（`sounddevice`, `faster-whisper`, `ctranslate2`，以及選用的 CUDA runtime wheels）。
把 venv 放在專案內可以避免不同專案彼此衝突，也能保持系統 Python 環境乾淨。

## 安裝

```powershell
# 在 repo 根目錄
cd path\to\SpeechToChat

# 建立 venv
python -m venv .venv

# 安裝依賴
.\.venv\Scripts\python.exe -m pip install -U pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

#（選用）跑測試
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

如果你想要「完全鎖版本」的依賴，請看 `requirements-freeze.txt`。

## 手動模式（不用熱鍵）

```powershell
cd path\to\SpeechToChat

# 列出麥克風
.\run.ps1 --list-devices

# 轉寫一段（按 Enter 開始、再按 Enter 結束）
.\run.ps1 --device cuda --model medium --language zh --input-device 22
```

## 熱鍵模式（Daemon + 小視窗 + 貼回終端機）

這個模式會跑：
- Python daemon（不開 console 視窗）用來把模型常駐在記憶體中
- AutoHotkey v2 腳本（小視窗 Start/Stop + 熱鍵）

### 設定

打開 `speech_to_chat.ahk`，調整：
- `MicNamePattern`：符合你筆電內建麥克風名稱的字串（用 `.\run.ps1 --list-devices` 找）
- `Device`：`cpu` 或 `cuda`
- `Model`：`medium`（預設）

### 使用方式

1. 安裝 AutoHotkey v2。
2. 執行 `speech_to_chat.ahk`（雙擊）。
3. 點一下你要貼上文字的終端機視窗（CMD 或 Windows Terminal）。
4. 按 `F9` 啟動 daemon 並打開小視窗。
5. 按 `F10` 開始錄音，再按一次 `F10` 結束並貼上/送出。
   - 小視窗的按鈕等效於 `F10`
   - 備用熱鍵：`Ctrl+Alt+Space`（某些程式會攔截 `F10`）
6. 結束：再按一次 `F9`，或直接點小視窗的 `X`。

備註：
- Windows 的音訊 device index 會變動，所以 daemon 是用「麥克風名稱 pattern」來選 mic。
- 如果沒有成功貼上，最快的檢查方式是看有沒有產生 `last.wav`（見下方）。

## 排錯（Troubleshooting）

Daemon IPC 目錄：
- `%TEMP%\speech_to_chat_daemon`

常用檔案：
- `state.json`：daemon 狀態 + 已解析到的麥克風
- `error.txt`：最近一次 traceback（UTF-8）
- `result.txt`：最近一次轉寫結果（UTF-8）
- `last.wav`：最近一次錄音（先聽這個確認麥克風是否真的有錄到聲音）

AHK log：
- `speech_to_chat.log`（git 會忽略）

編碼注意：
- `result.txt` 是 UTF-8，有些終端機可能會顯示亂碼；必要時用 Python 讀檔確認內容。

## GPU / CUDA 說明

- `faster-whisper` 使用的是 CTranslate2（不是 PyTorch 推論）。
- 若缺 CUDA runtime DLL，GPU 模式可能啟動失敗。本 repo 會盡力尋找 CUDA DLL，常見的 `cublas64_12.dll` 問題也會嘗試回落到 CPU。
- 如果遇到 `cublas64_12.dll is not found`，其中一個可行作法是把 CUDA runtime wheels 裝在本專案 venv：

```powershell
.\.venv\Scripts\python.exe -m pip install "cuda-toolkit[cublas,cudart,nvjitlink]==12.4.1"
```

## Roadmap

預計改善（依優先順序）：
- 用裝置的原生 sample rate 錄音，再 resample 到 16k
- 用 command queue 取代覆寫 `cmd.json` 的 IPC（避免 race / 掉指令）
- 小視窗顯示更清楚的錯誤與自動 CPU fallback 提示
- 對不同終端機（Windows Terminal, conhost 等）做更穩的貼上策略

## 開發

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -U pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

回報 GitHub issue 時，請不要貼上任何機密（API key、token、密碼）。

## 授權

GPL-3.0-only，詳見 `LICENSE`。


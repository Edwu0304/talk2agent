# talk2agent

[English](README.md)

> 機器人也要有語音輸入。

把任何命令列 AI（Codex CLI、Claude Code、OpenRouter、Ollama、或本地 LLM shell）變成即時語音助理。

`talk2agent` 擷取麥克風聲音，透過 Whisper 轉寫成文字，直接注入在前景的 AI 終端機視窗，不用手動複製貼上。

---

## 示範

*(可補一段 GIF，顯著提升採用率)*

```
你說話 → 文字出現在終端機 → AI 回應
```

範例

>「幫我解讀這個 Python 錯誤」  
>「寫一段 email 驗證的 regex」  
>「重新整理這個函式」

---

## 為什麼需要？

終端機 AI 很強，但每次打字輸入都拖慢節奏。

`talk2agent` 讓你直接用語音與 AI 對話，省去輸入的橋段。

傳統流程：  
>想 → 打字 → 編輯 → 再送  

改成：  
>想 → 說話 → AI 回應

從頭腦風暴到除錯、再到 prompt 迭代都更快速。

---

## 特色

* 即時語音轉文字
* 兼容所有終端機 AI agent
* 完全免複製貼上
* 以本地為優先
* Whisper / Faster-Whisper 支援
* 低延遲互動
* 手機式 prompt 工程

---

## 支援的 agent

* Codex CLI
* Claude Code
* OpenRouter CLI
* Ollama shell
* 任意終端機 LLM

---

## 快速開始（3 分鐘）

### 1. 複製

```bash
git clone https://github.com/Edwu0304/talk2agent.git
cd talk2agent
```

### 2. 安裝套件

```bash
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -U pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. 開始

```bash
.\.venv\Scripts\python.exe -m speech_ptt --device auto --model medium
```

啟動 `talk2agent.ahk`，按 `F9` 啟動 daemon，切到你的 agent 終端機說話，文字會自動送出。

---

## 環境需求

* Python 3.12+
* 麥克風裝置
* Windows / Linux / macOS
*（選用）NVIDIA GPU 加速 Whisper 推論

---

## 工作流程

```
麥克風
    ↓
錄音器
    ↓
Whisper 轉寫
    ↓
文字處理
    ↓
終端機注入
    ↓
AI agent（Codex / Claude / Ollama / 等）
```

`talk2agent` 不綁定某個模型或提供者，它是任何 CLI LLM 的語音介面層。

---

## 使用情境

* 與 Codex 對話
* 解放雙手的除錯
* 提升無障礙
* 與 LLM 腦力激盪
* 口述程式或文件
* 更快的 prompt 迭代

---

## 可選設定

你可以調整：

* Whisper 模型大小
* 輸入裝置
* 注入延遲
* 靜默門檻

（細節稍後可收錄在 `/docs`。）

---

## 安全與隱私

`talk2agent` 可完全在本地執行。

使用本地 Whisper 模型時，語音數據留在你的機器；除非你對應的 agent 本身會呼叫遠端 API，否則不會傳到外部。

---

## 貢獻

歡迎 PR 與想法。

發現錯誤或想要新功能就提 issue。

---

## 授權

MIT。詳見 `LICENSE`。

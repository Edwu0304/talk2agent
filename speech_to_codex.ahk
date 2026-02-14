; AutoHotkey v2 script: daemon + UI + hotkeys for push-to-talk dictation into a terminal.
;
; Hotkeys:
; - F9  : start/stop daemon + show/close the small window (X does the same as F9 stop)
; - F10 : start/stop recording (equivalent to clicking the UI button)
;
; Flow:
; - Start (F9): launches pythonw -m speech_ptt --daemon ... (no console), warms model once.
; - Record (F10): sends "start" to daemon, record immediately.
; - Stop (F10): sends "stop", waits for transcription, then pastes+Enter into captured terminal.

#Requires AutoHotkey v2.0
#SingleInstance Force

; Use a keyboard hook so hotkeys still work reliably when other apps register F-keys.
#UseHook

; -------- Config --------
; Register both virtual-key and scan-code variants. Some apps/IME/keyboard firmware
; can interfere with one but not the other.
HotkeyDaemon1 := "*F9"
HotkeyDaemon2 := "*SC043"  ; F9 scan code
HotkeyPTT1 := "*F10"
HotkeyPTT2 := "*SC044"     ; F10 scan code
HotkeyPTT3 := "^!Space"    ; fallback: Ctrl+Alt+Space (less likely to be intercepted)

Model := "medium"
Language := "zh"
Device := "cuda"          ; auto|cpu|cuda
ComputeType := "float16"  ; auto|float16|int8|int8_float16
BeamSize := 5
VadFilter := false

; Select mic by name pattern (device indices can change).
MicNamePattern := "麥克風排列 3"

SendEnter := true
DebugLog := true
StopTimeoutMs := 120000   ; max time to wait for transcription after stop
DaemonStartTimeoutMs := 15000
AutoStartDaemonOnPTT := false  ; user preference: keep F9=daemon, F10=recording

; -------- IPC --------
IpcDir := A_Temp "\speech_to_codex_daemon"
CmdFile := IpcDir "\cmd.json"
StateFile := IpcDir "\state.json"
ResultFile := IpcDir "\result.txt"
ErrorFile := IpcDir "\error.txt"
WavFile := IpcDir "\last.wav"

; -------- State --------
global gDaemonRunning := false
global gRecording := false
global gCmdId := 0
global gDaemonPid := 0
global gTargetHwnd := 0
global gLastTerminalHwnd := 0
global gLastTerminalClass := ""
global gSessionId := ""

global gGui := 0
global gTxtDaemon := 0
global gTxtStatus := 0
global gTxtMic := 0
global gTxtErr := 0
global gBtnToggle := 0
global gGuiClosing := false

SetWorkingDir A_ScriptDir
SendMode "Input"

Hotkey HotkeyDaemon1, ToggleDaemon
Hotkey HotkeyDaemon2, ToggleDaemon
Hotkey HotkeyPTT1, TogglePTT
Hotkey HotkeyPTT2, TogglePTT
Hotkey HotkeyPTT3, TogglePTT

Log("script started (PTT=" HotkeyPTT1 "/" HotkeyPTT2 "/" HotkeyPTT3 ", daemon=" HotkeyDaemon1 "/" HotkeyDaemon2 ")")

Log(msg) {
    global DebugLog
    if (!DebugLog) {
        return
    }
    try {
        FileAppend FormatTime(A_Now, "yyyy-MM-dd HH:mm:ss") " " msg "`n", A_ScriptDir "\speech_to_codex.log", "UTF-8"
    } catch {
        ; ignore
    }
}

EnsureIpcDir() {
    global IpcDir
    try DirCreate IpcDir
}

KillExistingDaemons() {
    ; Kill any python/pythonw processes running our daemon for this IPC dir.
    global IpcDir

    try {
        wmi := ComObjGet("winmgmts:")
        procs := wmi.ExecQuery("Select ProcessId,Name,CommandLine from Win32_Process where Name='pythonw.exe' or Name='python.exe'")
        for p in procs {
            cmd := p.CommandLine
            if (cmd = "" || cmd = 0) {
                continue
            }
            if (InStr(cmd, "-m speech_ptt") && InStr(cmd, "--daemon") && InStr(cmd, IpcDir)) {
                try {
                    ProcessClose(p.ProcessId)
                    Log("killed stale daemon pid=" p.ProcessId)
                } catch {
                    ; ignore
                }
            }
        }
    } catch as e {
        Log("KillExistingDaemons failed: " e.Message)
    }
}

JsonEscape(s) {
    s := StrReplace(s, "\", "\\")
    ; Escape double-quotes for JSON ( " -> \" ).
    s := StrReplace(s, '"', '\"')
    s := StrReplace(s, "`r", "\r")
    s := StrReplace(s, "`n", "\n")
    return s
}

WriteCmd(cmd) {
    global gCmdId, CmdFile
    EnsureIpcDir()
    gCmdId := gCmdId + 1
    payload := Format('{"id":{1},"cmd":"{2}"}', gCmdId, JsonEscape(cmd))
    tmp := CmdFile ".tmp"
    try FileDelete tmp
    ; MUST be BOM-free JSON: Python's json.loads will choke on UTF-8 BOM.
    FileAppend payload, tmp, "UTF-8-RAW"
    try FileMove tmp, CmdFile, 1
    Log("cmd written: id=" gCmdId " cmd=" cmd)
}

ReadFileUtf8(path) {
    try {
        return FileRead(path, "UTF-8")
    } catch {
        ; Some files are written as UTF-8 without BOM; be tolerant.
        try {
            return FileRead(path, "UTF-8-RAW")
        } catch {
            try {
                return FileRead(path)
            } catch {
                return ""
            }
        }
    }
}

StateGet(fieldName) {
    global StateFile
    txt := ReadFileUtf8(StateFile)
    if (txt = "") {
        return ""
    }
    ; Very small JSON extractor: matches "field":"value" or "field":number/null
    ; last_error is sanitized (first line only) by daemon.
    ; NOTE: In AHK regex patterns, backslash is literal in strings. Don't double-escape it.
    reStr := Format('"{1}"\s*:\s*"([^"]*)"', fieldName)
    if (RegExMatch(txt, reStr, &m)) {
        return m[1]
    }
    reNum := Format('"{1}"\s*:\s*([0-9]+)', fieldName)
    if (RegExMatch(txt, reNum, &m2)) {
        return m2[1]
    }
    reNull := Format('"{1}"\s*:\s*null', fieldName)
    if (RegExMatch(txt, reNull)) {
        return ""
    }
    return ""
}

IsSupportedTerminalHwnd(hwnd) {
    cls := ""
    try cls := WinGetClass("ahk_id " hwnd)
    if (cls = "ConsoleWindowClass" || cls = "CASCADIA_HOSTING_WINDOW_CLASS") {
        return true
    }
    return false
}

UpdateLastTerminal() {
    global gLastTerminalHwnd, gLastTerminalClass
    try {
        hwnd := WinGetID("A")
        cls := WinGetClass("ahk_id " hwnd)
        if (cls = "ConsoleWindowClass" || cls = "CASCADIA_HOSTING_WINDOW_CLASS") {
            gLastTerminalHwnd := hwnd
            gLastTerminalClass := cls
        }
    } catch {
        ; ignore
    }
}

BuildGui() {
    global gGui, gTxtDaemon, gTxtStatus, gTxtMic, gTxtErr, gBtnToggle
    if (gGui) {
        return
    }

    ; NOTE: variable names are case-insensitive in AHK v2, so don't name a variable "gui"
    ; or it will shadow the built-in Gui() constructor.
    wnd := Gui("+MinimizeBox", "SpeechToCodex")
    wnd.MarginX := 10
    wnd.MarginY := 10

    gTxtDaemon := wnd.AddText("w340", "Daemon: OFF")
    gTxtStatus := wnd.AddText("w340", "Status: -")
    gTxtMic := wnd.AddText("w340", "Mic: -")
    gTxtErr := wnd.AddText("w340", "Last error: -")
    gBtnToggle := wnd.AddButton("w340 h30", "Start Recording (F10 / Ctrl+Alt+Space)")
    gBtnToggle.OnEvent("Click", (*) => TogglePTT())

    wnd.OnEvent("Close", (*) => StopDaemonAndCloseUi())
    gGui := wnd
}

ShowGui() {
    global gGui
    BuildGui()
    ; Don't steal focus from the terminal (F10 should work immediately after F9).
    try gGui.Show("AutoSize NA")
}

CloseGui() {
    global gGui
    if (!gGui) {
        return
    }
    ; Stop periodic refresh before destroying controls.
    try SetTimer RefreshGui, 0
    global gGuiClosing := true
    try gGui.Destroy()
    gGui := 0
    global gTxtDaemon := 0
    global gTxtStatus := 0
    global gTxtMic := 0
    global gTxtErr := 0
    global gBtnToggle := 0
    global gGuiClosing := false
}

RefreshGui() {
    global gTxtDaemon, gTxtStatus, gTxtMic, gTxtErr, gBtnToggle
    global gDaemonRunning, gRecording
    global gGui, gGuiClosing

    if (!gGui || gGuiClosing) {
        return
    }
    if (!IsObject(gTxtDaemon) || !IsObject(gTxtStatus) || !IsObject(gTxtMic) || !IsObject(gTxtErr) || !IsObject(gBtnToggle)) {
        return
    }

    UpdateLastTerminal()

    pid := StateGet("daemon_pid")
    status := StateGet("status")
    micName := StateGet("mic_device_name")
    micIdx := StateGet("mic_device_index")
    lastErr := StateGet("last_error")

    daemonLine := "Daemon: " (gDaemonRunning ? "ON" : "OFF")
    if (pid != "") {
        daemonLine := daemonLine " (pid=" pid ")"
    }
    try gTxtDaemon.Text := daemonLine
    try gTxtStatus.Text := "Status: " (status != "" ? status : "-")
    if (micName != "") {
        try gTxtMic.Text := "Mic: " micName " (index=" micIdx ")"
    } else {
        try gTxtMic.Text := "Mic: -"
    }

    if (lastErr != "") {
        try gTxtErr.Text := "Last error: " lastErr
    } else {
        try gTxtErr.Text := "Last error: -"
    }

    if (gRecording) {
        try gBtnToggle.Text := "Stop Recording (F10 / Ctrl+Alt+Space)"
    } else {
        try gBtnToggle.Text := "Start Recording (F10 / Ctrl+Alt+Space)"
    }
}

StartDaemon() {
    global gDaemonRunning, DaemonStartTimeoutMs
    global Model, Language, Device, ComputeType, BeamSize, VadFilter, MicNamePattern
    global IpcDir, StateFile, ResultFile, ErrorFile
    global gDaemonPid

    if (gDaemonRunning) {
        return true
    }

    pyw := A_ScriptDir "\.venv\Scripts\pythonw.exe"
    if (!FileExist(pyw)) {
        ToolTip "Missing pythonw (create project .venv): " pyw
        SetTimer () => ToolTip(), -2500
        Log("daemon start failed: missing pythonw " pyw)
        return false
    }

    EnsureIpcDir()

    ; Stop any existing daemons for this IPC dir to avoid races/stale state.
    KillExistingDaemons()
    Sleep 150

    ; Clear stale command/result/error files. Do NOT delete state.json: if a daemon is
    ; already running and we fail to kill it for any reason, deleting state.json makes
    ; the launcher unable to detect that daemon.
    try FileDelete(CmdFile)
    try FileDelete(ResultFile)
    try FileDelete(ErrorFile)

    ; Session id lets us distinguish fresh state.json from stale ones.
    global gSessionId
    sess := Format("{1}_{2}", A_TickCount, Random(100000, 999999))
    gSessionId := sess

    args := Format(
        '"{1}" -m speech_ptt --daemon --ipc-dir "{2}" --session-id "{3}" --mic-name-pattern "{4}" --model {5} --language {6} --device {7} --compute-type {8} --beam-size {9} {10}',
        pyw,
        IpcDir,
        sess,
        MicNamePattern,
        Model,
        (Language != "" ? Language : "auto"),
        Device,
        ComputeType,
        BeamSize,
        (VadFilter ? "--vad-filter" : "")
    )

    ; Start hidden and capture pid so we can wait for the right instance.
    newPid := 0
    startStamp := A_Now
    Run args, A_ScriptDir, "Hide", &newPid
    Log("daemon started: " args " (pid=" newPid ")")

    ; Wait for a fresh state.json from this daemon launch.
    ; We prefer session_id, but fall back to file timestamp. Once we can attribute a
    ; fresh state.json to this launch, consider daemon started. (Warmup readiness is
    ; handled separately by TogglePTT's status gate.)
    t0 := A_TickCount
    startFileStamp := startStamp
    seenState := false
    seenFresh := false
    seenSidMismatch := false
    while (A_TickCount - t0 < DaemonStartTimeoutMs) {
        if (FileExist(StateFile)) {
            seenState := true
            try {
                ft := FileGetTime(StateFile, "M")
                if (ft >= startFileStamp) {
                    seenFresh := true
                }
            } catch {
                ; ignore
            }

            ; Prefer session_id when available (more precise than timestamps).
            sid := StateGet("session_id")
            if (sid != "" && sid != sess) {
                seenSidMismatch := true
                Sleep 50
                continue
            }
            ; If session_id missing, fall back to timestamp freshness.
            if (sid = "" && !seenFresh) {
                Sleep 50
                continue
            }

            pid := StateGet("daemon_pid")
            if (pid != "") {
                gDaemonPid := pid + 0
            }
            gDaemonRunning := true
            return true
        }
        Sleep 50
    }

    ToolTip "Daemon failed to start (timeout)"
    SetTimer () => ToolTip(), -2500
    reason := "state_missing"
    if (seenState && !seenFresh) {
        reason := "state_stale"
    } else if (seenSidMismatch) {
        reason := "session_id_mismatch"
    } else if (seenState) {
        reason := "unknown"
    }
    Log("daemon start timeout: " reason)
    ; Do NOT kill newPid here: on some systems pythonw spawns a child process (different pid),
    ; and killing the parent can race with recording/transcribing and create "no response".
    return false
}

StopDaemon() {
    global gDaemonRunning, gRecording, StopTimeoutMs, StateFile
    global gDaemonPid
    gRecording := false

    if (!gDaemonRunning) {
        return
    }

    ; Ask daemon to quit.
    WriteCmd("quit")
    Log("daemon quit requested")

    ; Wait a bit; if still around, try to kill by pid.
    pid := gDaemonPid
    if (pid = 0) {
        pid := StateGet("daemon_pid")
    }
    t0 := A_TickCount
    while (A_TickCount - t0 < 3000) {
        if (!FileExist(StateFile)) {
            break
        }
        st := StateGet("status")
        if (st = "exiting") {
            break
        }
        Sleep 50
    }

    if (pid != "") {
        try {
            if (ProcessExist(pid)) {
                ProcessClose(pid)
                Log("daemon process killed: pid=" pid)
            }
        } catch {
            ; ignore
        }
    }

    gDaemonRunning := false
    gDaemonPid := 0
}

StopDaemonAndCloseUi() {
    StopDaemon()
    CloseGui()
}

ToggleDaemon(*) {
    global gDaemonRunning
    try {
        Log("F9 pressed; daemonRunning=" (gDaemonRunning ? "1" : "0"))
        if (!gDaemonRunning) {
            ; Capture terminal before showing the UI (the UI may become active window).
            UpdateLastTerminal()
            ShowGui()
            SetTimer RefreshGui, 250
            RefreshGui()
            ok := StartDaemon()
            if (!ok) {
                RefreshGui()
                return
            }
            return
        }
        ; ON -> OFF
        StopDaemonAndCloseUi()
    } catch as e {
        ToolTip "Error: " e.Message
        SetTimer () => ToolTip(), -2500
        try {
            Log(Format("exception: {1} what={2} file={3} line={4}", e.Message, e.What, e.File, e.Line))
        } catch {
            Log("exception: " e.Message)
        }
    }
}

WaitForTranscript(stopCmdId) {
    global StopTimeoutMs, ResultFile, ErrorFile

    t0 := A_TickCount
    while (A_TickCount - t0 < StopTimeoutMs) {
        ; If error file has content, stop early.
        err := ReadFileUtf8(ErrorFile)
        if (Trim(err) != "") {
            return ""
        }
        ; Wait for daemon to report it has processed this stop cmd id.
        lastRes := StateGet("last_result_id")
        if (lastRes != "" && lastRes = stopCmdId) {
            if (FileExist(ResultFile)) {
                return Trim(ReadFileUtf8(ResultFile))
            }
            return ""
        }
        Sleep 100
    }
    return ""
}

TogglePTT(*) {
    global gDaemonRunning, gRecording, gTargetHwnd, gLastTerminalHwnd
    global SendEnter
    try {
        Log("F10 pressed; daemonRunning=" (gDaemonRunning ? "1" : "0") " recording=" (gRecording ? "1" : "0"))
        if (!gDaemonRunning) {
            if (AutoStartDaemonOnPTT) {
                UpdateLastTerminal()
                ShowGui()
                SetTimer RefreshGui, 250
                RefreshGui()
                if (!StartDaemon()) {
                    ToolTip "Daemon failed to start. Press F9 to retry."
                    SetTimer () => ToolTip(), -2000
                    Log("ptt refused: daemon not running (autostart failed)")
                    RefreshGui()
                    return
                }
                RefreshGui()
            } else {
                ToolTip "Press F9 to start daemon first."
                SetTimer () => ToolTip(), -1500
                Log("ptt refused: daemon not running")
                return
            }
        }

        st := StateGet("status")
        if (st = "starting" || st = "warming" || st = "booting") {
            ToolTip "Daemon warming up... wait a moment."
            SetTimer () => ToolTip(), -1500
            Log("ptt refused: daemon not ready; status=" st)
            return
        }

        if (!gRecording) {
            ; Capture terminal to paste into. Prefer currently active supported terminal; else use last seen.
            UpdateLastTerminal()
            hwnd := 0
            try hwnd := WinGetID("A")
            if (IsSupportedTerminalHwnd(hwnd)) {
                gTargetHwnd := hwnd
            } else if (gLastTerminalHwnd && IsSupportedTerminalHwnd(gLastTerminalHwnd)) {
                gTargetHwnd := gLastTerminalHwnd
            } else {
                ToolTip "Focus your terminal, then press F10 to start."
                SetTimer () => ToolTip(), -2000
                Log("ptt refused: no terminal hwnd")
                return
            }

            WriteCmd("start")
            gRecording := true
            RefreshGui()
            ToolTip "Recording... (F10 to stop)"
            SetTimer () => ToolTip(), -1200
            return
        }

        ; Stop
        WriteCmd("stop")
        stopId := gCmdId
        gRecording := false
        RefreshGui()

        ToolTip "Transcribing..."
        SetTimer () => ToolTip(), -1200
        transcript := WaitForTranscript(stopId)
        if (transcript = "") {
            err := Trim(ReadFileUtf8(ErrorFile))
            if (err != "") {
                ToolTip "Transcribe error (see error.txt)"
                SetTimer () => ToolTip(), -2500
                Log("transcribe error: " err)
            } else {
                ToolTip "(no transcript)"
                SetTimer () => ToolTip(), -5000
                Log("no transcript")
            }
            return
        }

        oldClip := ClipboardAll()
        A_Clipboard := transcript
        ClipWait 1

        if (WinExist("ahk_id " gTargetHwnd)) {
            WinActivate "ahk_id " gTargetHwnd
            WinWaitActive "ahk_id " gTargetHwnd, , 1
            Send "+{Insert}"
            if (SendEnter) {
                Send "{Enter}"
            }
            Log("sent to hwnd=" gTargetHwnd)
        } else {
            ToolTip "Target terminal not found; copied to clipboard only."
            SetTimer () => ToolTip(), -2000
            Log("target hwnd missing; clipboard only")
        }

        Sleep 1500
        A_Clipboard := oldClip
        gTargetHwnd := 0
    } catch as e {
        ToolTip "Error: " e.Message
        SetTimer () => ToolTip(), -2500
        try {
            Log(Format("exception: {1} what={2} file={3} line={4}", e.Message, e.What, e.File, e.Line))
        } catch {
            Log("exception: " e.Message)
        }
    }
}

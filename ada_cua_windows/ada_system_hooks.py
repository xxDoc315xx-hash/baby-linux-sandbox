"""
ada_system_hooks.py — Zero-dependency Hybrid System Layer for Desktop Ada (Windows).

Provides safe, explicit OS and browser hooks alongside visual CUA fallback:
1. Win32 native helpers (list/focus windows, active window info, clipboard, safe app launch).
2. Windows UI Automation (UIA) read-only control scanner & InvokePattern clicker (no mouse hijack when supported).
3. Chrome/Edge CDP (Chrome DevTools Protocol) localhost-only client over Python stdlib sockets
   (read page text/buttons, send keys/clicks/text directly inside a tab in the background).

Safety design:
- CDP connects strictly to 127.0.0.1 (never remote hosts).
- No arbitrary LLM-generated shell execution or destructive file operations.
- Launching apps uses an explicit allowlist of common Windows apps or http(s) URLs.
- All functions degrade cleanly on non-Windows OS or when Chrome/Edge debug port is off.
"""

from __future__ import annotations

import base64
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import webbrowser
from typing import Any


IS_WINDOWS = sys.platform == "win32"

CDP_HOST = "127.0.0.1"
CDP_DEFAULT_PORT = 9222

# Strict allowlist for safe app launching (no arbitrary shell execution)
SAFE_APP_ALLOWLIST: dict[str, tuple[str, ...]] = {
    "chrome": ("chrome.exe", "chrome"),
    "google chrome": ("chrome.exe", "chrome"),
    "edge": ("msedge.exe", "msedge"),
    "microsoft edge": ("msedge.exe", "msedge"),
    "notepad": ("notepad.exe",),
    "calc": ("calc.exe",),
    "calculator": ("calc.exe",),
    "explorer": ("explorer.exe",),
    "files": ("explorer.exe",),
    "file explorer": ("explorer.exe",),
    "paint": ("mspaint.exe",),
    "cmd": ("cmd.exe",),
    "terminal": ("wt.exe", "powershell.exe"),
    "powershell": ("powershell.exe",),
    "task manager": ("taskmgr.exe",),
    "taskmgr": ("taskmgr.exe",),
    "vscode": ("code.cmd", "code.exe", "code"),
    "vs code": ("code.cmd", "code.exe", "code"),
    "code": ("code.cmd", "code.exe", "code"),
    "discord": ("Discord.exe",),
    "steam": ("steam.exe",),
    "settings": ("ms-settings:",),
}

# Map friendly key names to CDP Input.dispatchKeyEvent payloads
_CDP_KEY_MAP: dict[str, tuple[str, str, int]] = {
    "enter": ("Enter", "Enter", 13),
    "return": ("Enter", "Enter", 13),
    "space": (" ", "Space", 32),
    "escape": ("Escape", "Escape", 27),
    "esc": ("Escape", "Escape", 27),
    "tab": ("Tab", "Tab", 9),
    "backspace": ("Backspace", "Backspace", 8),
    "delete": ("Delete", "Delete", 46),
    "up": ("ArrowUp", "ArrowUp", 38),
    "arrowup": ("ArrowUp", "ArrowUp", 38),
    "down": ("ArrowDown", "ArrowDown", 40),
    "arrowdown": ("ArrowDown", "ArrowDown", 40),
    "left": ("ArrowLeft", "ArrowLeft", 37),
    "arrowleft": ("ArrowLeft", "ArrowLeft", 37),
    "right": ("ArrowRight", "ArrowRight", 39),
    "arrowright": ("ArrowRight", "ArrowRight", 39),
    "home": ("Home", "Home", 36),
    "end": ("End", "End", 35),
    "pageup": ("PageUp", "PageUp", 33),
    "pagedown": ("PageDown", "PageDown", 34),
}


# ---------------------------------------------------------------------------
# 1. Win32 Native System Hooks
# ---------------------------------------------------------------------------

def _get_win32_user32():
    if not IS_WINDOWS:
        return None
    try:
        return ctypes.windll.user32
    except Exception:
        return None


def get_window_rect(hwnd: int) -> tuple[int, int, int, int] | None:
    """Return (left, top, width, height) for a window handle on Windows."""
    user32 = _get_win32_user32()
    if not user32 or not hwnd:
        return None
    try:
        rect = wintypes.RECT()
        if not user32.GetWindowRect(int(hwnd), ctypes.byref(rect)):
            return None
        w = rect.right - rect.left
        h = rect.bottom - rect.top
        if w <= 20 or h <= 20:
            return None
        return (int(rect.left), int(rect.top), int(w), int(h))
    except Exception:
        return None


def list_open_windows(exclude_titles: tuple[str, ...] = ("Ada Desktop",)) -> list[dict[str, Any]]:
    """List visible titled top-level windows on Windows."""
    user32 = _get_win32_user32()
    if not user32:
        return []
    results: list[dict[str, Any]] = []
    fg_hwnd = 0
    try:
        fg_hwnd = int(user32.GetForegroundWindow() or 0)
    except Exception:
        fg_hwnd = 0

    exclude_low = tuple(t.lower() for t in exclude_titles if t)

    EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def _callback(hwnd, _lparam):
        try:
            if not user32.IsWindowVisible(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value.strip()
            if not title:
                return True
            t_low = title.lower()
            if any(ex in t_low for ex in exclude_low):
                return True
            rect = get_window_rect(int(hwnd))
            if not rect:
                return True
            results.append({
                "hwnd": int(hwnd),
                "title": title[:160],
                "rect": rect,
                "is_active": int(hwnd) == fg_hwnd,
            })
        except Exception:
            pass
        return True

    try:
        user32.EnumWindows(EnumWindowsProc(_callback), 0)
    except Exception:
        return []

    results.sort(key=lambda w: (not w["is_active"], w["title"].lower()))
    return results[:40]


def get_active_window_info() -> dict[str, Any] | None:
    """Return {hwnd, title, rect} for the current foreground window."""
    user32 = _get_win32_user32()
    if not user32:
        return None
    try:
        hwnd = int(user32.GetForegroundWindow() or 0)
        if not hwnd:
            return None
        length = user32.GetWindowTextLengthW(hwnd)
        title = ""
        if length > 0:
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value.strip()
        return {
            "hwnd": hwnd,
            "title": title,
            "rect": get_window_rect(hwnd),
        }
    except Exception:
        return None


def focus_window_hwnd(hwnd: int) -> bool:
    """Bring an existing HWND cleanly to the foreground (restoring if minimized)."""
    user32 = _get_win32_user32()
    if not user32 or not hwnd:
        return False
    try:
        h = int(hwnd)
        if not user32.IsWindow(h):
            return False
        if user32.IsIconic(h):
            user32.ShowWindow(h, 9)  # SW_RESTORE
        user32.SetForegroundWindow(h)
        return True
    except Exception:
        return False


def focus_window_by_title(query: str) -> tuple[bool, str]:
    """Find a visible window whose title contains query and bring it to front."""
    q = (query or "").strip().lower()
    if not q:
        return False, "No window name provided."
    if not IS_WINDOWS:
        return False, "Window focus requires Windows."
    wins = list_open_windows(exclude_titles=())
    exact = [w for w in wins if w["title"].lower() == q]
    matches = exact or [w for w in wins if q in w["title"].lower()]
    if not matches:
        return False, f"No open window matching '{query}'."
    target = matches[0]
    ok = focus_window_hwnd(target["hwnd"])
    if ok:
        return True, f"Focused window: {target['title']}"
    return False, f"Windows blocked focusing '{target['title']}'."


def read_clipboard_text() -> tuple[bool, str]:
    """Read plain Unicode text from the Windows clipboard."""
    if not IS_WINDOWS:
        return False, "Clipboard hook requires Windows."
    user32 = _get_win32_user32()
    kernel32 = getattr(ctypes, "windll", None) and ctypes.windll.kernel32
    if not user32 or not kernel32:
        return False, "Win32 clipboard API unavailable."
    CF_UNICODETEXT = 13
    opened = False
    try:
        if not user32.OpenClipboard(None):
            return False, "Clipboard is busy right now."
        opened = True
        if not user32.IsClipboardFormatAvailable(CF_UNICODETEXT):
            return True, ""
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return True, ""
        ptr = kernel32.GlobalLock(handle)
        if not ptr:
            return False, "Could not lock clipboard memory."
        try:
            text = ctypes.wstring_at(ptr)
            return True, text[:4000]
        finally:
            kernel32.GlobalUnlock(handle)
    except Exception as err:
        return False, str(err)
    finally:
        if opened:
            try:
                user32.CloseClipboard()
            except Exception:
                pass


def launch_safe_app(target: str) -> tuple[bool, str]:
    """Launch an allowlisted Windows app or open an http(s) URL safely."""
    raw = (target or "").strip()
    if not raw:
        return False, "No app or URL provided."
    low = raw.lower()

    # Allow http(s) URLs cleanly
    if re.match(r"^https?://\S+$", raw, flags=re.IGNORECASE):
        try:
            webbrowser.open(raw)
            return True, f"Opened URL: {raw}"
        except Exception as err:
            return False, f"Could not open URL: {err}"

    if not IS_WINDOWS:
        return False, "App launching is only available on Windows."

    candidates = SAFE_APP_ALLOWLIST.get(low)
    if not candidates:
        allowed_names = ", ".join(sorted({"chrome", "edge", "notepad", "calculator", "explorer", "paint", "terminal", "vscode", "discord", "steam", "settings"}))
        return False, f"'{raw}' isn't on the safe app allowlist ({allowed_names})."

    for exe in candidates:
        try:
            if exe.endswith(":"):
                os.startfile(exe)  # type: ignore[attr-defined]
                return True, f"Opened {raw}."
            found = shutil.which(exe)
            if found:
                subprocess.Popen([found], close_fds=True)
                return True, f"Launched {raw}."
            os.startfile(exe)  # type: ignore[attr-defined]
            return True, f"Launched {raw}."
        except Exception:
            continue
    return False, f"Could not find {raw} installed on this PC."


# ---------------------------------------------------------------------------
# 2. Windows UI Automation (UIA) Read-Only Control Scanner + Invoke Clicker
# ---------------------------------------------------------------------------

def _ps_uia_script(hwnd: int, action: str = "list", name_query: str = "", max_items: int = 35) -> str:
    safe_name = name_query.replace("'", "''")[:120]
    safe_max = max(5, min(60, int(max_items)))
    hwnd_int = int(hwnd)
    if action == "invoke":
        return f"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$root = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]{hwnd_int})
if (-not $root) {{ '{{"ok":false,"error":"Window not found"}}'; exit 0 }}
$cond = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::IsOffscreenProperty, $false)
$all = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond)
$q = '{safe_name}'.ToLower()
$best = $null
foreach ($el in $all) {{
  $n = ''
  try {{ $n = [string]$el.Current.Name }} catch {{}}
  if (-not $n) {{ continue }}
  $nl = $n.ToLower()
  if ($nl -eq $q) {{ $best = $el; break }}
  if (-not $best -and $nl.Contains($q)) {{ $best = $el }}
}}
if (-not $best) {{ '{{"ok":false,"error":"Control not found"}}'; exit 0 }}
$invoked = $false
try {{
  $pat = $best.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern)
  if ($pat) {{ $pat.Invoke(); $invoked = $true }}
}} catch {{}}
$r = $best.Current.BoundingRectangle
$out = @{{
  ok = $true
  invoked = $invoked
  name = [string]$best.Current.Name
  x = [int]($r.Left + ($r.Width / 2))
  y = [int]($r.Top + ($r.Height / 2))
  w = [int]$r.Width
  h = [int]$r.Height
}}
$out | ConvertTo-Json -Compress
"""
    return f"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$root = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]{hwnd_int})
if (-not $root) {{ '[]'; exit 0 }}
$cond = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::IsOffscreenProperty, $false)
$all = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond)
$allow = @('Button','Edit','TabItem','MenuItem','Hyperlink','ComboBox','CheckBox','RadioButton','ListItem')
$items = @()
foreach ($el in $all) {{
  if ($items.Count -ge {safe_max}) {{ break }}
  try {{
    $ct = $el.Current.ControlType.ProgrammaticName -replace '^ControlType\\.', ''
    if ($allow -notcontains $ct) {{ continue }}
    $n = ([string]$el.Current.Name).Trim()
    if (-not $n) {{ continue }}
    $r = $el.Current.BoundingRectangle
    if ($r.Width -le 2 -or $r.Height -le 2 -or [double]::IsInfinity($r.Left)) {{ continue }}
    $items += @{{
      name = $n.Substring(0, [Math]::Min(80, $n.Length))
      type = $ct
      x = [int]($r.Left + ($r.Width / 2))
      y = [int]($r.Top + ($r.Height / 2))
      w = [int]$r.Width
      h = [int]$r.Height
    }}
  }} catch {{}}
}}
ConvertTo-Json -InputObject $items -Compress
"""


def read_window_uia_controls(hwnd: int, max_items: int = 30, timeout_s: float = 4.5) -> list[dict[str, Any]]:
    """Read visible named interactive controls from a Windows HWND using UI Automation."""
    if not IS_WINDOWS or not hwnd:
        return []
    ps_exe = shutil.which("powershell.exe") or shutil.which("powershell")
    if not ps_exe:
        return []
    script = _ps_uia_script(hwnd, action="list", max_items=max_items)
    try:
        proc = subprocess.run(
            [ps_exe, "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            text=True,
            timeout=timeout_s,
            creationflags=0x08000000 if IS_WINDOWS else 0,  # CREATE_NO_WINDOW
        )
        raw = (proc.stdout or "").strip()
        if not raw:
            return []
        data = json.loads(raw)
        if isinstance(data, dict):
            return [data]
        return data if isinstance(data, list) else []
    except Exception:
        return []


def invoke_window_uia_control(hwnd: int, name_query: str, timeout_s: float = 4.5) -> dict[str, Any]:
    """Try invoking a named UIA control directly (no mouse move when InvokePattern works)."""
    if not IS_WINDOWS or not hwnd or not (name_query or "").strip():
        return {"ok": False, "error": "UIA invoke unavailable."}
    ps_exe = shutil.which("powershell.exe") or shutil.which("powershell")
    if not ps_exe:
        return {"ok": False, "error": "PowerShell unavailable."}
    script = _ps_uia_script(hwnd, action="invoke", name_query=name_query)
    try:
        proc = subprocess.run(
            [ps_exe, "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            text=True,
            timeout=timeout_s,
            creationflags=0x08000000 if IS_WINDOWS else 0,
        )
        raw = (proc.stdout or "").strip()
        if not raw:
            return {"ok": False, "error": "No UIA response."}
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {"ok": False, "error": "Bad UIA response."}
    except Exception as err:
        return {"ok": False, "error": str(err)}


# ---------------------------------------------------------------------------
# 3. Chrome / Edge CDP (Localhost-Only, Pure Stdlib RFC 6455 WebSocket Client)
# ---------------------------------------------------------------------------

def _validate_localhost_ws(ws_url: str) -> tuple[str, int, str]:
    parsed = urllib.parse.urlparse(ws_url)
    if parsed.scheme != "ws":
        raise ValueError("CDP WebSocket URL must use ws://")
    host = (parsed.hostname or "").lower()
    if host not in ("127.0.0.1", "localhost"):
        raise ValueError("Refusing non-localhost CDP connection.")
    port = int(parsed.port or CDP_DEFAULT_PORT)
    path = parsed.path or "/"
    if parsed.query:
        path += f"?{parsed.query}"
    return host, port, path


def _ws_send_text(sock: socket.socket, payload: str) -> None:
    data = payload.encode("utf-8")
    mask = os.urandom(4)
    header = bytearray([0x81])  # FIN + text frame
    length = len(data)
    if length < 126:
        header.append(0x80 | length)
    elif length < 65536:
        header.append(0x80 | 126)
        header.extend(struct.pack("!H", length))
    else:
        header.append(0x80 | 127)
        header.extend(struct.pack("!Q", length))
    header.extend(mask)
    masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
    sock.sendall(bytes(header) + masked)


def _ws_recv_exact(sock: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("CDP WebSocket closed")
        buf.extend(chunk)
    return bytes(buf)


def _ws_recv_text(sock: socket.socket) -> str:
    fragments = bytearray()
    while True:
        b1, b2 = _ws_recv_exact(sock, 2)
        fin = (b1 & 0x80) != 0
        opcode = b1 & 0x0F
        masked = (b2 & 0x80) != 0
        length = b2 & 0x7F
        if length == 126:
            length = struct.unpack("!H", _ws_recv_exact(sock, 2))[0]
        elif length == 127:
            length = struct.unpack("!Q", _ws_recv_exact(sock, 8))[0]
        mask = _ws_recv_exact(sock, 4) if masked else b""
        payload = _ws_recv_exact(sock, length)
        if masked:
            payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        if opcode == 0x8:  # close
            raise ConnectionError("CDP closed connection")
        if opcode == 0x9:  # ping -> reply pong
            try:
                pmask = os.urandom(4)
                phead = bytearray([0x8A, 0x80 | min(len(payload), 125)])
                phead.extend(pmask)
                pbody = payload[:125]
                sock.sendall(bytes(phead) + bytes(b ^ pmask[i % 4] for i, b in enumerate(pbody)))
            except Exception:
                pass
            continue
        if opcode == 0xA:  # pong
            continue
        if opcode in (0x1, 0x0):
            fragments.extend(payload)
            if fin:
                return fragments.decode("utf-8", errors="replace")


def cdp_call(ws_url: str, method: str, params: dict[str, Any] | None = None, timeout_s: float = 4.5) -> dict[str, Any]:
    """Execute one CDP command over a short-lived localhost WebSocket."""
    host, port, path = _validate_localhost_ws(ws_url)
    key = base64.b64encode(os.urandom(16)).decode("ascii")
    expected_accept = base64.b64encode(
        hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode("ascii")).digest()
    ).decode("ascii")

    sock = socket.create_connection((host, port), timeout=timeout_s)
    sock.settimeout(timeout_s)
    try:
        handshake = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        )
        sock.sendall(handshake.encode("ascii"))
        resp = bytearray()
        while b"\r\n\r\n" not in resp:
            chunk = sock.recv(1024)
            if not chunk:
                raise ConnectionError("CDP handshake failed")
            resp.extend(chunk)
        head = resp.decode("latin-1", errors="replace")
        if "101" not in head.splitlines()[0] or expected_accept.lower() not in head.lower():
            raise ConnectionError("CDP WebSocket upgrade rejected")

        msg_id = 1
        _ws_send_text(sock, json.dumps({"id": msg_id, "method": method, "params": params or {}}))
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            raw = _ws_recv_text(sock)
            data = json.loads(raw)
            if data.get("id") == msg_id:
                if "error" in data:
                    raise RuntimeError(str(data["error"]))
                return data.get("result") or {}
        raise TimeoutError(f"CDP {method} timed out")
    finally:
        try:
            sock.close()
        except Exception:
            pass


def cdp_list_tabs(port: int = CDP_DEFAULT_PORT, timeout_s: float = 0.45) -> list[dict[str, Any]]:
    """Return open page tabs from Chrome/Edge remote debugging port on localhost."""
    url = f"http://{CDP_HOST}:{int(port)}/json/list"
    try:
        with urllib.request.urlopen(url, timeout=timeout_s) as resp:
            raw = json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception:
        return []
    tabs: list[dict[str, Any]] = []
    if not isinstance(raw, list):
        return tabs
    for item in raw:
        if not isinstance(item, dict):
            continue
        if item.get("type") != "page":
            continue
        ws_url = str(item.get("webSocketDebuggerUrl") or "")
        if not ws_url:
            continue
        tabs.append({
            "id": str(item.get("id") or ""),
            "title": str(item.get("title") or "").strip()[:160],
            "url": str(item.get("url") or "").strip()[:400],
            "ws_url": ws_url,
        })
    return tabs


def cdp_is_available(port: int = CDP_DEFAULT_PORT) -> bool:
    return bool(cdp_list_tabs(port=port, timeout_s=0.25))


def cdp_pick_tab(query: str = "", port: int = CDP_DEFAULT_PORT) -> dict[str, Any] | None:
    tabs = cdp_list_tabs(port=port)
    if not tabs:
        return None
    q = (query or "").strip().lower()
    if q:
        for tab in tabs:
            if q in tab["title"].lower() or q in tab["url"].lower():
                return tab
    # Skip empty/new-tab/AI Studio tabs if another tab is open
    preferred = [
        t for t in tabs
        if not t["url"].startswith(("chrome://", "edge://", "devtools://"))
        and "aistudio.google.com" not in t["url"].lower()
    ]
    return preferred[0] if preferred else tabs[0]


def cdp_eval_js(tab: dict[str, Any], expression: str, timeout_s: float = 3.5) -> Any:
    res = cdp_call(
        tab["ws_url"],
        "Runtime.evaluate",
        {"expression": expression, "returnByValue": True, "awaitPromise": False},
        timeout_s=timeout_s,
    )
    exc = res.get("exceptionDetails")
    if exc:
        raise RuntimeError(str(exc))
    return (res.get("result") or {}).get("value")


def cdp_read_page_snapshot(tab: dict[str, Any], max_chars: int = 1800) -> dict[str, Any]:
    """Read title, URL, visible text, canvas presence, and clickable buttons from a CDP tab."""
    expr = f"""(() => {{
      const txt = (document.body?.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, {int(max_chars)});
      const btns = Array.from(document.querySelectorAll('button, a[href], [role="button"], input[type="submit"]'))
        .filter(el => {{
          const r = el.getBoundingClientRect();
          return r.width > 4 && r.height > 4 && r.top < window.innerHeight + 200;
        }})
        .slice(0, 20)
        .map(el => (el.innerText || el.value || el.getAttribute('aria-label') || '').trim().replace(/\\s+/g, ' ').slice(0, 60))
        .filter(Boolean);
      return {{
        title: document.title || '',
        url: location.href || '',
        hasCanvas: !!document.querySelector('canvas'),
        text: txt,
        buttons: Array.from(new Set(btns)).slice(0, 15)
      }};
    }})()"""
    val = cdp_eval_js(tab, expr)
    return val if isinstance(val, dict) else {}


def cdp_send_key(tab: dict[str, Any], key_name: str, hold_ms: int = 55) -> bool:
    """Send a keypress directly inside the CDP tab without touching the OS mouse/focus."""
    raw = (key_name or "").strip()
    if not raw:
        return False
    low = raw.lower()
    text_char = ""
    if low in _CDP_KEY_MAP:
        key, code, vk = _CDP_KEY_MAP[low]
        if low in ("enter", "return"):
            text_char = "\r"
        elif low == "space":
            text_char = " "
    elif len(raw) == 1 and raw.isalpha():
        key = raw.lower()
        code = f"Key{raw.upper()}"
        vk = ord(raw.upper())
        text_char = key
    elif len(raw) == 1 and raw.isdigit():
        key = raw
        code = f"Digit{raw}"
        vk = ord(raw)
        text_char = raw
    else:
        key, code, vk = raw, raw, 0

    base: dict[str, Any] = {
        "key": key,
        "code": code,
        "windowsVirtualKeyCode": vk,
        "nativeVirtualKeyCode": vk,
    }
    if text_char:
        base["text"] = text_char
        base["unmodifiedText"] = text_char
    cdp_call(tab["ws_url"], "Input.dispatchKeyEvent", {"type": "keyDown", **base})
    if hold_ms > 0:
        time.sleep(min(0.4, hold_ms / 1000.0))
    cdp_call(tab["ws_url"], "Input.dispatchKeyEvent", {"type": "keyUp", **base})
    return True


def cdp_focus_canvas(tab: dict[str, Any]) -> bool:
    """Focus the page's largest HTML5 <canvas> inside the tab (no OS window focus steal)."""
    expr = """(() => {
      const canvases = Array.from(document.querySelectorAll('canvas'));
      if (!canvases.length) return false;
      canvases.sort((a, b) => (b.width * b.height) - (a.width * a.height));
      const c = canvases[0];
      if (!c.hasAttribute('tabindex')) c.setAttribute('tabindex', '0');
      c.focus();
      return true;
    })()"""
    try:
        return bool(cdp_eval_js(tab, expr, timeout_s=2.5))
    except Exception:
        return False


def cdp_click_viewport(tab: dict[str, Any], norm_x: float, norm_y: float) -> bool:
    """Click normalized 0..1000 viewport coordinates directly inside the CDP tab."""
    dims = cdp_eval_js(tab, "({w: window.innerWidth || 1280, h: window.innerHeight || 720})")
    w = max(1, int((dims or {}).get("w") or 1280))
    h = max(1, int((dims or {}).get("h") or 720))
    vx = max(0.0, min(float(w - 1), (float(norm_x) / 1000.0) * w))
    vy = max(0.0, min(float(h - 1), (float(norm_y) / 1000.0) * h))
    cdp_call(tab["ws_url"], "Input.dispatchMouseEvent", {"type": "mousePressed", "x": vx, "y": vy, "button": "left", "clickCount": 1})
    time.sleep(0.04)
    cdp_call(tab["ws_url"], "Input.dispatchMouseEvent", {"type": "mouseReleased", "x": vx, "y": vy, "button": "left", "clickCount": 1})
    return True


def cdp_click_text(tab: dict[str, Any], target_text: str) -> bool:
    """Click the first visible button/link matching target_text inside the tab."""
    q = json.dumps((target_text or "").strip().lower()[:100])
    expr = f"""(() => {{
      const q = {q};
      if (!q) return false;
      const els = Array.from(document.querySelectorAll('button, a, [role="button"], input[type="submit"], [role="menuitem"]'));
      const exact = els.find(el => (el.innerText || el.value || el.getAttribute('aria-label') || '').trim().toLowerCase() === q);
      const match = exact || els.find(el => (el.innerText || el.value || el.getAttribute('aria-label') || '').trim().toLowerCase().includes(q));
      if (!match) return false;
      match.click();
      return true;
    }})()"""
    return bool(cdp_eval_js(tab, expr))


def cdp_type_text(tab: dict[str, Any], text: str, submit: bool = False) -> bool:
    """Insert text into the currently focused element in the CDP tab."""
    if text:
        cdp_call(tab["ws_url"], "Input.insertText", {"text": str(text)})
    if submit:
        time.sleep(0.06)
        cdp_send_key(tab, "enter", hold_ms=35)
    return True


def cdp_capture_jpeg(tab: dict[str, Any], quality: int = 68, timeout_s: float = 6.5) -> tuple[bytes, int, int]:
    """
    Capture the browser tab directly from Chrome/Edge's renderer over CDP (no OS window crop,
    works even if another window covers Chrome). Falls back to largest <canvas>.toDataURL if needed.
    Returns (jpeg_bytes, viewport_w, viewport_h).
    """
    safe_q = max(30, min(90, int(quality)))
    vw, vh = 1280, 720
    try:
        dims = cdp_eval_js(tab, "({w: window.innerWidth || 1280, h: window.innerHeight || 720})", timeout_s=3.0)
        if isinstance(dims, dict):
            vw = max(1, int(dims.get("w") or 1280))
            vh = max(1, int(dims.get("h") or 720))
    except Exception:
        pass

    try:
        res = cdp_call(
            tab["ws_url"],
            "Page.captureScreenshot",
            {"format": "jpeg", "quality": safe_q, "fromSurface": True},
            timeout_s=timeout_s,
        )
        b64 = res.get("data") if isinstance(res, dict) else None
        if isinstance(b64, str) and b64:
            return base64.b64decode(b64), vw, vh
    except Exception:
        pass

    # Fallback: capture largest HTML5 canvas directly (great for PokéRogue even when backgrounded)
    expr = f"""(() => {{
      const canvases = Array.from(document.querySelectorAll('canvas'));
      if (!canvases.length) return '';
      canvases.sort((a, b) => (b.width * b.height) - (a.width * a.height));
      const c = canvases[0];
      try {{ return c.toDataURL('image/jpeg', {safe_q / 100.0:.2f}); }} catch {{ return ''; }}
    }})()"""
    data_url = cdp_eval_js(tab, expr, timeout_s=timeout_s)
    if isinstance(data_url, str) and data_url.startswith("data:image/jpeg;base64,"):
        raw_b64 = data_url.split(",", 1)[1]
        return base64.b64decode(raw_b64), vw, vh
    raise RuntimeError("CDP screenshot returned empty image (tab may be minimized or blocked).")


# ---------------------------------------------------------------------------
# 4. Live Status Summary (for honest Desktop Ada awareness)
# ---------------------------------------------------------------------------

def build_system_status_summary(port: int = CDP_DEFAULT_PORT) -> str:
    """Short real-time plain-English status of what system hooks are currently reachable."""
    win_status = "Win32 + UIA ready" if IS_WINDOWS else "Non-Windows (Win32/UIA inactive)"
    tabs = cdp_list_tabs(port=port, timeout_s=0.35)
    if tabs:
        preview = "; ".join(
            f'"{(t["title"] or "(untitled)")[:60]}" ({t["url"][:70]})'
            for t in tabs[:6]
        )
        cdp_status = f"CDP live ({len(tabs)} tab{'s' if len(tabs) != 1 else ''} on 127.0.0.1:{port}: {preview})"
    else:
        cdp_status = (
            f"CDP offline (start Chrome/Edge with --remote-debugging-port={port} "
            "--user-data-dir=<folder> to unlock background tab control)"
        )
    return f"Hybrid System Hooks: {win_status} | {cdp_status} | Visual CUA fallback ready."

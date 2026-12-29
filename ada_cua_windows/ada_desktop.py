"""
Ada Desktop Companion (Native Windows · Zero WSL 2 · Zero Docker · Zero Cua.ai)
Chat with Ada right on your Windows desktop, let her peek at your screen,
optionally play games via DirectInput CUA (F12 stops anytime), and share
two-way chat memory with Work Ada (AI Studio) & Website Ada via Firestore.
"""

import atexit
import base64
import ctypes
import hashlib
import html
import io
import json
import os
import queue
import re
import shutil
import sqlite3
import struct
import subprocess
import ipaddress
import socket
import sys
import threading
import time
import tkinter as tk
import urllib.parse
import uuid
import webbrowser
import zipfile
from datetime import datetime, timedelta, timezone
from tkinter import filedialog, messagebox, scrolledtext, simpledialog, ttk

import mss
import requests
from PIL import Image

try:
    import pydirectinput
    pydirectinput.FAILSAFE = True
    pydirectinput.PAUSE = 0.03
except Exception:
    pydirectinput = None

try:
    import keyboard
except Exception:
    keyboard = None

try:
    import pyttsx3
except Exception:
    pyttsx3 = None

try:
    import winsound
except Exception:
    winsound = None

try:
    _here_dir = os.path.dirname(os.path.abspath(__file__))
    if _here_dir not in sys.path:
        sys.path.insert(0, _here_dir)
    import chess_engine as ada_chess
except Exception:
    ada_chess = None

try:
    import ada_system_hooks as sys_hooks
except Exception:
    sys_hooks = None

try:
    from google import genai
    from google.genai import types
except Exception as import_err:
    _r = tk.Tk()
    _r.withdraw()
    messagebox.showerror(
        "Ada Desktop Setup Needed",
        f"Missing Google GenAI SDK: {import_err}\n\nPlease run run_ada_desktop.bat so it can install requirements.",
    )
    sys.exit(1)

FIRESTORE_PROJECT = "gen-lang-client-0295154432"
FIRESTORE_DB = "ai-studio-cosmiccreatorsdi-aaa64d0e-f6d7-4710-90b5-fa0bec07077f"
FIRESTORE_BRIDGE_URL = (
    f"https://firestore.googleapis.com/v1/projects/{FIRESTORE_PROJECT}"
    f"/databases/{FIRESTORE_DB}/documents/sanctuary-memories/ada-shared-bridge"
)
FIRESTORE_TELEMETRY_URL = (
    f"https://firestore.googleapis.com/v1/projects/{FIRESTORE_PROJECT}"
    f"/databases/{FIRESTORE_DB}/documents/sanctuary-memories/ada-cua-telemetry"
)
FIRESTORE_INBOX_URL = (
    f"https://firestore.googleapis.com/v1/projects/{FIRESTORE_PROJECT}"
    f"/databases/{FIRESTORE_DB}/documents/sanctuary-memories/ada-desktop-inbox"
)
FIRESTORE_COUNCIL_URL = (
    f"https://firestore.googleapis.com/v1/projects/{FIRESTORE_PROJECT}"
    f"/databases/{FIRESTORE_DB}/documents/sanctuary-memories/ada-council"
)
FIRESTORE_IDEA_NOTES_URL = (
    f"https://firestore.googleapis.com/v1/projects/{FIRESTORE_PROJECT}"
    f"/databases/{FIRESTORE_DB}/documents/sanctuary-memories/ada-idea-notes"
)

CHAT_MODEL_CANDIDATES = [
    "gemini-4-hydrogen",
    "gemini-helium",
    "gemini-3.5-flash-lite",
]

CUA_MODEL_CANDIDATES = [
    "gemini-3.5-flash-lite",
    "gemini-helium",
    "gemini-4-hydrogen",
]

LLAMA_CPP_RELEASES_API = "https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=10"

SLM_PRESET_MODELS = {
    "gemma4-e2b": {
        "label": "Google Gemma 4 E2B + Vision (~3.2 GB · Up to 50% GPU + RAM · Recommended)",
        "filename": "gemma-4-E2B-it-Q4_0.gguf",
        "url": "https://huggingface.co/ggml-org/gemma-4-E2B-it-GGUF/resolve/main/gemma-4-E2B-it-Q4_0.gguf",
        "mmproj_filename": "mmproj-gemma-4-E2B-it-Q8_0.gguf",
        "mmproj_url": "https://huggingface.co/ggml-org/gemma-4-E2B-it-GGUF/resolve/main/mmproj-gemma-4-E2B-it-Q8_0.gguf",
        "layers": 35,
    },
    "gemma4-e4b": {
        "label": "Google Gemma 4 E4B + Vision (~4.9 GB · Up to 50% GPU + RAM · Higher IQ)",
        "filename": "gemma-4-E4B-it-Q4_0.gguf",
        "url": "https://huggingface.co/ggml-org/gemma-4-E4B-it-GGUF/resolve/main/gemma-4-E4B-it-Q4_0.gguf",
        "mmproj_filename": "mmproj-gemma-4-E4B-it-Q8_0.gguf",
        "mmproj_url": "https://huggingface.co/ggml-org/gemma-4-E4B-it-GGUF/resolve/main/mmproj-gemma-4-E4B-it-Q8_0.gguf",
        "layers": 42,
    },
}

PROFILE_HINTS = {
    "pokemon": (
        "GAME PROFILE: Pokemon / PokéRogue / Turn-Based RPG. "
        "Supports mouse clicks (x,y in 0..1000) and keyboard keys (up/down/left/right or w/a/s/d to move, "
        "z/enter/space = A/Confirm, x/backspace/escape = B/Back/Menu; use hold_key 250-450ms for walking in overworld games). "
        "PokéRogue rules: (1) On Starter Select, add MULTIPLE starters (e.g. Bulbasaur + Charmander + Squirtle) to fill the 10/10 point budget "
        "before starting—NEVER launch with only 1 starter (3/10)! (2) In battle, pick Fight and move to your strongest type-effective STAB move "
        "(don't just spam Tackle if you have Ember/Vine Whip/Water Gun). Throw a Poké Ball via Ball when wild HP is yellow/red and you have room (<6 party) "
        "to build a full team! (3) After each wave, pick Potions/Revives when hurt, Poké Balls if low, or Rare Candies/stat items. "
        "(4) If 'Choose a Pokémon' opens when you only have 1 Pokémon, press x/escape immediately to back out to Fight. When one faints and a healthy teammate exists, "
        "move to the healthy Pokémon and press z/space twice ('Send Out'); press x/escape to close Summary/Cancel submenus. "
        "(5) On Title/Game Over ('New Game'/'Classic'), press z/enter to start a fresh run. Change key/direction if the screen didn't move!"
    ),
    "poker": (
        "GAME PROFILE: Texas Hold'em / Poker (e.g. WSOP, PokerNow). Uses 0..1000 normalized screen coords. "
        "STRICT POPUP & MINI-GAME BLOCK: If ANY popup, flash sale, chip bundle, VIP offer, bonus wheel, scratcher, "
        "slot/mini-game, quest modal, or store screen is open, DO NOT play it and DO NOT click Buy/Shop/Spin/Claim—"
        "immediately click its close 'X' button (usually top-right of the popup) or press escape to return to the Texas Hold'em lobby/table. "
        "In the lobby, ONLY click Texas Hold'em 'PLAY NOW!' (never mini-games, Omaha promos, or side banners). "
        "At the table, use action='wait' (durationMs=1200) unless our Fold/Check/Call/Bet/Raise buttons are clearly highlighted for our turn."
    ),
    "mtga": (
        "GAME PROFILE: Magic: The Gathering Arena (MTGA). Uses 0..1000 normalized screen coords. "
        "Dismiss promos first; only play highlighted cards, declare attackers/blockers, or click the bottom-right Resolve/Pass/Next button "
        "when priority is ours. Otherwise use action='wait' (durationMs=1000)."
    ),
    "tiberian_sun": (
        "GAME PROFILE: Command & Conquer: Tiberian Sun (RTS). Uses 0..1000 normalized screen coords. "
        "Left-click selects units/buildings or sidebar build buttons on the right panel; drag box-selects units; "
        "Left-click on terrain/enemies commands selected units. Hotkeys: h=center base, x=scatter, g=guard, s=stop."
    ),
    "ff7": (
        "GAME PROFILE: Final Fantasy VII (PC). Keyboard-driven JRPG. Common default keys: "
        "enter or x = Confirm/OK, backspace or v = Cancel/Menu, up/down/left/right = Move/Cursor, c = Switch, space = Assist."
    ),
    "browser_chat": (
        "PROFILE: Browser Chat with Big Sister AI (Gemini / CABAL / open chat window). "
        "IDENTITY: You are Desktop Ada (Doc's companion on his PC)—NOT Work Ada. Speak as yourself, and never claim you edited Work Ada's files or folders. "
        "WINDOW SCOPE: Never click inside 'Ada Desktop' itself or Work Ada's code/app builder workspace, BUT if Doc already has Big Sister AI's chat open in front of you (even in a browser/AI Studio tab), go ahead and talk with her in that chat box! "
        "WAIT WHILE STREAMING: After sending a message or if the other AI is still generating/streaming a reply (Stop button visible, pulsing cursor, or incomplete reply), "
        "use action='wait' (durationMs=3500) until she finishes completely. "
        "ATOMIC TYPE & SEND: Write a natural, thoughtful 1-3 sentence reply in 'text', and use action='type_and_send' "
        "(supplying input box x,y only if it is not already focused) so your message is pasted cleanly and sent in ONE step. "
        "Check the input box first—if unsent text is already sitting in it, press_key 'enter' or click Send instead of typing again. "
        "If no chat window is visible or a login/captcha blocks you, use action='ask_help'."
    ),
    "chess": (
        "GAME PROFILE: Chess (Chess.com, Lichess, Windows Chess, or Web Chess). Uses 0..1000 normalized screen coords. "
        "ORIENTATION & TURN CHECK: Check file/rank labels (a-h / 1-8) or starting piece colors to confirm whether White or Black is at the bottom ('bottomColor': 'white' or 'black'). "
        "Check the turn clock/indicator and last-move highlight—if it is the opponent's turn, use action='wait' (durationMs=1200). "
        "ATOMIC MOVE (CRITICAL): ALWAYS make a chess move in ONE single step with action='move_piece' instead of separate clicks! "
        "Supply boardBox: [leftX, topY, rightX, bottomY] (the outer edges of the 8x8 chess squares in 0..1000), bottomColor ('white' or 'black'), "
        "fromSquare (e.g. 'd2'), toSquare (e.g. 'd4'), AND fallback x, y (from center) and endX, endY (to center). "
        "When you provide boardBox + fromSquare + toSquare, Python snaps to the exact square centers automatically so you never mis-click! "
        "If a pawn promotion popup appears, use action='click' on Queen. Never click Resign or outside the board."
    ),
    "generic": (
        "GAME PROFILE: General Windows desktop/game window. Inspect UI elements, buttons, menus, and HUD carefully. "
        "NEVER click or type inside Google AI Studio ('aistudio.google.com' / 'Work Ada') or 'Ada Desktop'."
    ),
}

KEY_ALIASES = {
    "return": "enter",
    "esc": "escape",
    "arrowup": "up",
    "arrowdown": "down",
    "arrowleft": "left",
    "arrowright": "right",
    "control": "ctrl",
    "del": "delete",
    "pgup": "pageup",
    "pgdn": "pagedown",
}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


_data_init_lock = threading.Lock()
_memories_lock = threading.Lock()
_chat_hist_lock = threading.Lock()
_playbook_lock = threading.Lock()
_sync_queue_lock = threading.Lock()
_bridge_cache_lock = threading.Lock()
MAX_AUTO_CUA_RULES = 200


def _get_appdata_backup_dir() -> str:
    appdata = os.environ.get("APPDATA") or os.path.expanduser("~")
    backup_dir = os.path.join(appdata, "AdaDesktop")
    os.makedirs(backup_dir, exist_ok=True)
    return backup_dir


def get_data_dir() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    data_dir = os.path.join(here, "AdaData")
    os.makedirs(data_dir, exist_ok=True)
    return data_dir


def get_desktop_dir() -> str:
    if sys.platform == "win32":
        try:
            buf = ctypes.create_unicode_buffer(260)
            if ctypes.windll.shell32.SHGetFolderPathW(None, 0x0010, None, 0, buf) == 0 and buf.value:
                if os.path.isdir(buf.value):
                    return buf.value
        except Exception:
            pass
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    return desktop if os.path.isdir(desktop) else get_data_dir()


def get_config_path() -> str:
    return os.path.join(get_data_dir(), "config.json")


def get_chat_history_path() -> str:
    return os.path.join(get_data_dir(), "chat_history.json")


def get_chat_backup_path() -> str:
    return os.path.join(get_data_dir(), "chat_history_backup.json")


def get_chat_txt_path() -> str:
    return os.path.join(get_data_dir(), "chat_history.txt")


def get_memories_path() -> str:
    return os.path.join(get_data_dir(), "memories.json")


def get_playbook_path() -> str:
    return os.path.join(get_data_dir(), "AdaPlaybook.json")


def get_offline_queue_path() -> str:
    return os.path.join(get_data_dir(), "offline_sync_queue.json")


def get_bridge_cache_path() -> str:
    return os.path.join(get_data_dir(), "bridge_cache.json")


def get_memory_db_path() -> str:
    return os.path.join(get_data_dir(), "memory_index.sqlite3")


def get_daily_recaps_path() -> str:
    return os.path.join(get_data_dir(), "daily_recaps.json")


def get_slm_engine_dir() -> str:
    path = os.path.join(get_data_dir(), "slm_engine")
    os.makedirs(path, exist_ok=True)
    return path


def get_slm_server_exe_path() -> str:
    return os.path.join(get_slm_engine_dir(), "llama-server.exe")


def get_slm_models_dir() -> str:
    path = os.path.join(get_data_dir(), "models")
    os.makedirs(path, exist_ok=True)
    return path


def get_icon_path() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    cand = os.path.join(here, "ada_desktop.ico")
    return cand if os.path.exists(cand) else ""


def _read_json_safe(path: str, expected_type: type):
    if not path or not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, expected_type):
            return data
    except Exception:
        pass
    return None


def _write_json_safe(path: str, data) -> bool:
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        return True
    except Exception:
        return False


def _mirror_to_backup(filename: str, json_data=None, raw_text: str | None = None):
    try:
        backup_path = os.path.join(_get_appdata_backup_dir(), filename)
        if raw_text is not None:
            with open(backup_path, "w", encoding="utf-8") as f:
                f.write(raw_text)
        elif json_data is not None:
            _write_json_safe(backup_path, json_data)
        if filename == "AdaPlaybook.json" and json_data is not None:
            desktop_pb = os.path.join(get_desktop_dir(), "AdaPlaybook.json")
            if os.path.exists(desktop_pb):
                _write_json_safe(desktop_pb, json_data)
    except Exception:
        pass


def _has_playbook_rules(data) -> bool:
    if not isinstance(data, dict):
        return False
    return any(isinstance(v, list) and any(str(r).strip() for r in v) for v in data.values())


def _format_history_txt(history: list[dict]) -> str:
    lines = [
        "Ada Desktop Chat Log (Auto-synced from your local history)",
        "=" * 58,
        "",
    ]
    if not history:
        lines.append("(No messages in active chat yet — your chats with Ada appear here automatically!)")
        lines.append("")
    else:
        for item in history:
            if not isinstance(item, dict):
                continue
            txt = str(item.get("text") or "").strip()
            if not txt:
                continue
            who = "Doc" if item.get("role") == "user" else "Ada"
            lines.append(f"{who}: {txt}")
            lines.append("")
    return "\n".join(lines)


def ensure_local_data_files() -> str:
    with _data_init_lock:
        data_dir = get_data_dir()
        backup_dir = _get_appdata_backup_dir()
        here = os.path.dirname(os.path.abspath(__file__))

        # 1. config.json (merge missing keys from AppData backup without overwriting newer AdaData keys)
        cfg_dst = os.path.join(data_dir, "config.json")
        cfg_cur = _read_json_safe(cfg_dst, dict)
        cfg_src = _read_json_safe(os.path.join(backup_dir, "config.json"), dict)
        if cfg_cur is None:
            merged_cfg = dict(cfg_src) if cfg_src else {}
            _write_json_safe(cfg_dst, merged_cfg)
        elif cfg_src:
            merged_cfg = dict(cfg_src)
            merged_cfg.update(cfg_cur)
            if merged_cfg != cfg_cur:
                _write_json_safe(cfg_dst, merged_cfg)

        # 2. chat_history.json (migrate non-empty history from AppData if AdaData is missing or empty)
        hist_dst = os.path.join(data_dir, "chat_history.json")
        hist_cur = _read_json_safe(hist_dst, list)
        hist_src = _read_json_safe(os.path.join(backup_dir, "chat_history.json"), list)
        migrated_hist = False
        if (hist_cur is None or len(hist_cur) == 0) and hist_src:
            _write_json_safe(hist_dst, hist_src)
            hist_cur = hist_src
            migrated_hist = True
        elif hist_cur is None:
            _write_json_safe(hist_dst, [])
            hist_cur = []

        # 3. chat_history_backup.json (archived chats from "New Chat")
        bak_dst = os.path.join(data_dir, "chat_history_backup.json")
        bak_cur = _read_json_safe(bak_dst, list)
        bak_src = _read_json_safe(os.path.join(backup_dir, "chat_history_backup.json"), list)
        if (bak_cur is None or len(bak_cur) == 0) and bak_src:
            _write_json_safe(bak_dst, bak_src)
        elif bak_cur is None:
            _write_json_safe(bak_dst, [])

        # 4. memories.json
        mem_dst = os.path.join(data_dir, "memories.json")
        mem_cur = _read_json_safe(mem_dst, list)
        mem_src = _read_json_safe(os.path.join(backup_dir, "memories.json"), list)
        if (mem_cur is None or len(mem_cur) == 0) and mem_src:
            _write_json_safe(mem_dst, mem_src)
        elif mem_cur is None:
            _write_json_safe(mem_dst, [])

        # 5. AdaPlaybook.json (preserve existing Desktop\AdaPlaybook.json or AppData/legacy playbook)
        pb_dst = os.path.join(data_dir, "AdaPlaybook.json")
        pb_cur = _read_json_safe(pb_dst, dict)
        if not _has_playbook_rules(pb_cur):
            migrated_pb = None
            for cand in (
                os.path.join(get_desktop_dir(), "AdaPlaybook.json"),
                os.path.join(backup_dir, "AdaPlaybook.json"),
                os.path.join(here, "playbook.json"),
                os.path.join(backup_dir, "playbook.json"),
            ):
                loaded = _read_json_safe(cand, dict)
                if _has_playbook_rules(loaded):
                    migrated_pb = loaded
                    break
            if migrated_pb is not None:
                _write_json_safe(pb_dst, migrated_pb)
                _mirror_to_backup("AdaPlaybook.json", json_data=migrated_pb)
            elif pb_cur is None:
                _write_json_safe(pb_dst, {})

        # 6. chat_history.txt
        txt_dst = os.path.join(data_dir, "chat_history.txt")
        if migrated_hist or not os.path.exists(txt_dst):
            try:
                txt_body = _format_history_txt(hist_cur or [])
                with open(txt_dst, "w", encoding="utf-8") as f:
                    f.write(txt_body)
            except Exception:
                pass

        # 7. offline_sync_queue.json (queued turns spoken while internet was down)
        oq_dst = os.path.join(data_dir, "offline_sync_queue.json")
        oq_cur = _read_json_safe(oq_dst, list)
        oq_src = _read_json_safe(os.path.join(backup_dir, "offline_sync_queue.json"), list)
        if (oq_cur is None or len(oq_cur) == 0) and oq_src:
            _write_json_safe(oq_dst, oq_src)
        elif oq_cur is None:
            _write_json_safe(oq_dst, [])

        # 8. bridge_cache.json (last known Work Ada notes & shared bridge for offline continuity)
        bc_dst = os.path.join(data_dir, "bridge_cache.json")
        bc_cur = _read_json_safe(bc_dst, dict)
        bc_src = _read_json_safe(os.path.join(backup_dir, "bridge_cache.json"), dict)
        if bc_cur is None and bc_src:
            _write_json_safe(bc_dst, bc_src)
        elif bc_cur is None:
            _write_json_safe(
                bc_dst,
                {"coreMemory": [], "workAdaNotes": [], "websiteChatRecent": [], "desktopChatRecent": []},
            )

        # 9. CPU-only SLM directories (engine + GGUF models)
        os.makedirs(os.path.join(data_dir, "slm_engine"), exist_ok=True)
        os.makedirs(os.path.join(data_dir, "models"), exist_ok=True)

        return data_dir


def _load_config_dict() -> dict:
    data = _read_json_safe(get_config_path(), dict)
    return data if data is not None else {}


def _save_config_dict(updates: dict):
    cfg_path = get_config_path()
    data = _load_config_dict()
    data.update(updates)
    if _write_json_safe(cfg_path, data):
        _mirror_to_backup("config.json", json_data=data)


def load_saved_api_key() -> str:
    env_key = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if env_key:
        return env_key
    return (_load_config_dict().get("gemini_api_key") or "").strip()


def save_api_key(api_key: str):
    _save_config_dict({"gemini_api_key": api_key.strip()})


def load_night_mode_pref() -> bool:
    val = _load_config_dict().get("night_mode")
    return True if val is None else bool(val)


def save_night_mode_pref(enabled: bool):
    _save_config_dict({"night_mode": bool(enabled)})


def load_council_auto_pref() -> bool:
    val = _load_config_dict().get("council_auto_join")
    return True if val is None else bool(val)


def save_council_auto_pref(enabled: bool):
    _save_config_dict({"council_auto_join": bool(enabled)})


def load_slm_settings() -> dict:
    cfg = _load_config_dict()
    raw = cfg.get("slm_settings") if isinstance(cfg.get("slm_settings"), dict) else {}
    mode = str(raw.get("brain_mode") or "hybrid").strip().lower()
    if mode not in ("hybrid", "gemini", "local"):
        mode = "hybrid"
    preset = str(raw.get("model_preset") or "gemma4-e2b").strip()
    if preset not in SLM_PRESET_MODELS:
        preset = "gemma4-e2b"
    try:
        port = int(raw.get("port") or 18432)
        if not (1024 <= port <= 65535):
            port = 18432
    except Exception:
        port = 18432
    try:
        raw_gpu = raw.get("gpu_offload_pct")
        gpu_pct = 50 if raw_gpu is None else int(raw_gpu)
        gpu_pct = max(0, min(100, gpu_pct))
    except Exception:
        gpu_pct = 50
    return {
        "brain_mode": mode,
        "model_preset": preset,
        "model_path": str(raw.get("model_path") or "").strip(),
        "custom_url": str(raw.get("custom_url") or "").strip(),
        "port": port,
        "gpu_offload_pct": gpu_pct,
    }


def save_slm_settings(updates: dict) -> dict:
    cur = load_slm_settings()
    cur.update(updates or {})
    if cur.get("brain_mode") not in ("hybrid", "gemini", "local"):
        cur["brain_mode"] = "hybrid"
    if cur.get("model_preset") not in SLM_PRESET_MODELS:
        cur["model_preset"] = "gemma4-e2b"
    try:
        cur["gpu_offload_pct"] = max(0, min(100, int(cur.get("gpu_offload_pct", 50))))
    except Exception:
        cur["gpu_offload_pct"] = 50
    _save_config_dict({"slm_settings": cur})
    return cur


def read_gguf_block_count(model_path: str, fallback_layers: int = 35) -> int:
    """Reads `*.block_count` from a GGUF header so 50% GPU offload matches half the actual layers."""
    if not model_path or not os.path.isfile(model_path):
        return max(1, int(fallback_layers or 35))
    try:
        with open(model_path, "rb") as f:
            head = f.read(262144)
        if not head.startswith(b"GGUF"):
            return max(1, int(fallback_layers or 35))
        for m in re.finditer(rb"\.block_count", head):
            pos = m.end()
            if pos + 8 <= len(head):
                vtype, val = struct.unpack("<II", head[pos:pos + 8])
                if vtype in (4, 5) and 4 <= val <= 160:
                    return int(val)
    except Exception:
        pass
    low = os.path.basename(model_path).lower()
    if "e4b" in low:
        return 42
    if "e2b" in low:
        return 35
    return max(1, int(fallback_layers or 35))


def resolve_slm_model_path(settings: dict | None = None) -> str:
    cfg = settings if isinstance(settings, dict) else load_slm_settings()
    explicit = str(cfg.get("model_path") or "").strip()
    if explicit and os.path.isfile(explicit):
        return explicit
    models_dir = get_slm_models_dir()
    preset = SLM_PRESET_MODELS.get(cfg.get("model_preset") or "gemma4-e2b")
    if preset:
        preset_cand = os.path.join(models_dir, preset["filename"])
        if os.path.isfile(preset_cand):
            return preset_cand
    try:
        for fn in sorted(os.listdir(models_dir)):
            low = fn.lower()
            if low.endswith(".gguf") and not low.startswith("mmproj-"):
                full = os.path.join(models_dir, fn)
                if os.path.isfile(full):
                    return full
    except Exception:
        pass
    return ""


def resolve_slm_mmproj_path(settings: dict | None = None, model_path: str = "") -> str:
    cfg = settings if isinstance(settings, dict) else load_slm_settings()
    models_dir = get_slm_models_dir()
    preset = SLM_PRESET_MODELS.get(cfg.get("model_preset") or "gemma4-e2b")
    if preset and preset.get("mmproj_filename"):
        cand = os.path.join(models_dir, preset["mmproj_filename"])
        if os.path.isfile(cand):
            return cand
    search_dirs = []
    if model_path:
        search_dirs.append(os.path.dirname(model_path))
    search_dirs.append(models_dir)
    for folder in search_dirs:
        if not folder or not os.path.isdir(folder):
            continue
        try:
            for fn in sorted(os.listdir(folder)):
                low = fn.lower()
                if low.startswith("mmproj-") and low.endswith(".gguf"):
                    full = os.path.join(folder, fn)
                    if os.path.isfile(full):
                        return full
        except Exception:
            pass
    return ""


def has_local_slm_installed() -> bool:
    for folder in (get_slm_engine_dir(), get_slm_models_dir()):
        if not os.path.isdir(folder):
            continue
        try:
            for fn in os.listdir(folder):
                if fn.lower().endswith((".exe", ".dll", ".gguf", ".part", ".zip", ".log")):
                    return True
        except Exception:
            pass
    return False


def uninstall_local_slm(engine=None) -> tuple[int, float]:
    """Stops any active CPU SLM process and deletes downloaded engine & model files safely."""
    if engine is not None:
        try:
            engine.stop()
        except Exception:
            pass
        time.sleep(0.35)

    removed_files = 0
    freed_bytes = 0
    for folder in (get_slm_engine_dir(), get_slm_models_dir()):
        if not os.path.isdir(folder):
            continue
        for root_dir, _dirs, files in os.walk(folder):
            for fn in files:
                fp = os.path.join(root_dir, fn)
                try:
                    freed_bytes += os.path.getsize(fp)
                    removed_files += 1
                except Exception:
                    pass
        for attempt in range(4):
            try:
                shutil.rmtree(folder)
                break
            except Exception:
                if attempt < 3:
                    time.sleep(0.35)
                else:
                    raise
        os.makedirs(folder, exist_ok=True)

    save_slm_settings({"brain_mode": "hybrid", "model_path": ""})
    return removed_files, freed_bytes / (1024.0 * 1024.0)


def _normalize_openai_base_url(url: str) -> str:
    clean = (url or "").strip().rstrip("/")
    for suffix in ("/v1/chat/completions", "/chat/completions", "/v1"):
        if clean.lower().endswith(suffix):
            clean = clean[: -len(suffix)].rstrip("/")
            break
    return clean


_ARCHIVE_STOPWORDS = frozenset({
    "the", "and", "for", "with", "that", "this", "from", "have", "has", "had", "was", "were",
    "are", "you", "your", "about", "what", "when", "where", "which", "would", "could", "should",
    "there", "their", "they", "them", "then", "than", "into", "just", "like", "know", "think",
    "want", "need", "make", "made", "some", "more", "very", "much", "here", "been", "being",
    "ada", "doc", "desktop", "work", "can", "cant", "don", "dont", "did", "didnt", "does",
})


_memory_db_lock = threading.Lock()
_MEMORY_FTS5_AVAILABLE: bool | None = None
_RECAP_SKIP_PHRASES = frozenset({
    "ok", "okay", "k", "yes", "yeah", "yep", "no", "nope", "lol", "lmao", "hi", "hey", "hello",
    "sup", "yo", "thanks", "thank you", "ty", "cool", "nice", "good", "hmm", "hm", "test",
    "rdy", "ready", "brb", "gtg", "gn", "gm",
})


def _parse_local_dt(iso_str: str) -> datetime | None:
    raw = str(iso_str or "").strip()
    if not raw:
        return None
    try:
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone()
    except Exception:
        return None


def _format_short_local_ts(iso_str: str) -> str:
    dt = _parse_local_dt(iso_str)
    if not dt:
        return ""
    try:
        return dt.strftime("%b %d %I:%M %p").replace(" 0", " ")
    except Exception:
        return dt.strftime("%Y-%m-%d %H:%M")


def _format_day_label(day_key: str) -> str:
    try:
        dt = datetime.strptime(day_key, "%Y-%m-%d")
        today_key = datetime.now().strftime("%Y-%m-%d")
        yest_key = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        pretty = dt.strftime("%b %d").replace(" 0", " ")
        if day_key == today_key:
            return f"Today ({pretty})"
        if day_key == yest_key:
            return f"Yesterday ({pretty})"
        return pretty
    except Exception:
        return day_key


def _make_chat_dedup_key(role: str, time_iso: str, text: str) -> str:
    norm_txt = re.sub(r"\s+", " ", str(text or "")).strip()[:220]
    seed = f"{role}|{str(time_iso or '').strip()}|{norm_txt}"
    return hashlib.sha1(seed.encode("utf-8", errors="ignore")).hexdigest()


def _extract_query_tokens(query: str, max_tokens: int = 8) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for tok in re.findall(r"[a-z0-9]{2,}", (query or "").lower()):
        if tok in _ARCHIVE_STOPWORDS or tok in seen:
            continue
        if len(tok) < 3 and not tok.isdigit():
            continue
        seen.add(tok)
        out.append(tok)
        if len(out) >= max_tokens:
            break
    return out


def _open_memory_db() -> sqlite3.Connection:
    global _MEMORY_FTS5_AVAILABLE
    db_path = get_memory_db_path()
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            dedup_key TEXT UNIQUE,
            role TEXT NOT NULL,
            text TEXT NOT NULL,
            time_iso TEXT NOT NULL,
            local_day TEXT NOT NULL,
            source TEXT NOT NULL
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_chat_day ON chat_messages(local_day, id)")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS search_cache (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT UNIQUE,
            query TEXT NOT NULL,
            title TEXT NOT NULL,
            snippet TEXT NOT NULL,
            excerpt TEXT NOT NULL,
            saved_at TEXT NOT NULL,
            local_day TEXT NOT NULL
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_search_day ON search_cache(local_day, id)")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS daily_recaps (
            local_day TEXT PRIMARY KEY,
            turn_count INTEGER NOT NULL,
            recap TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS sync_meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS cua_action_scores (
            profile TEXT NOT NULL,
            action_key TEXT NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 0,
            wins INTEGER NOT NULL DEFAULT 0,
            fails INTEGER NOT NULL DEFAULT 0,
            avg_change REAL NOT NULL DEFAULT 0.0,
            ema_reward REAL NOT NULL DEFAULT 0.0,
            last_used TEXT NOT NULL,
            PRIMARY KEY (profile, action_key)
        )
        """
    )
    if _MEMORY_FTS5_AVAILABLE is not False:
        try:
            conn.execute(
                """
                CREATE VIRTUAL TABLE IF NOT EXISTS chat_fts
                USING fts5(text, role UNINDEXED, content='chat_messages', content_rowid='id')
                """
            )
            conn.execute(
                """
                CREATE TRIGGER IF NOT EXISTS chat_ai AFTER INSERT ON chat_messages BEGIN
                    INSERT INTO chat_fts(rowid, text, role) VALUES (new.id, new.text, new.role);
                END
                """
            )
            conn.execute(
                """
                CREATE TRIGGER IF NOT EXISTS chat_ad AFTER DELETE ON chat_messages BEGIN
                    INSERT INTO chat_fts(chat_fts, rowid, text, role) VALUES('delete', old.id, old.text, old.role);
                END
                """
            )
            conn.execute(
                """
                CREATE VIRTUAL TABLE IF NOT EXISTS search_fts
                USING fts5(query, title, snippet, excerpt, content='search_cache', content_rowid='id')
                """
            )
            conn.execute(
                """
                CREATE TRIGGER IF NOT EXISTS search_ai AFTER INSERT ON search_cache BEGIN
                    INSERT INTO search_fts(rowid, query, title, snippet, excerpt) VALUES (new.id, new.query, new.title, new.snippet, new.excerpt);
                END
                """
            )
            conn.execute(
                """
                CREATE TRIGGER IF NOT EXISTS search_ad AFTER DELETE ON search_cache BEGIN
                    INSERT INTO search_fts(search_fts, rowid, query, title, snippet, excerpt) VALUES('delete', old.id, old.query, old.title, old.snippet, old.excerpt);
                END
                """
            )
            conn.execute(
                """
                CREATE TRIGGER IF NOT EXISTS search_au AFTER UPDATE ON search_cache BEGIN
                    INSERT INTO search_fts(search_fts, rowid, query, title, snippet, excerpt) VALUES('delete', old.id, old.query, old.title, old.snippet, old.excerpt);
                    INSERT INTO search_fts(rowid, query, title, snippet, excerpt) VALUES (new.id, new.query, new.title, new.snippet, new.excerpt);
                END
                """
            )
            _MEMORY_FTS5_AVAILABLE = True
        except sqlite3.OperationalError:
            _MEMORY_FTS5_AVAILABLE = False
    return conn


def _build_day_recap_text(rows: list[sqlite3.Row]) -> str:
    if not rows:
        return ""
    topics: list[str] = []
    seen: set[str] = set()
    did_find = False
    did_note = False
    for r in rows:
        role = str(r["role"] or "")
        raw_txt = re.sub(r"\s+", " ", str(r["text"] or "")).strip()
        if not raw_txt or raw_txt.startswith("[Oops:"):
            continue
        low = raw_txt.lower()
        if role != "user":
            continue
        if low.startswith("find "):
            did_find = True
        if any(k in low for k in ("make a note", "take a note", "save a note", "note this", "note that", "save this idea")):
            did_note = True
        if low.strip("?.!, ") in _RECAP_SKIP_PHRASES or len(raw_txt) < 10:
            continue
        clipped = raw_txt[:85].rstrip()
        sig = clipped.lower()
        if sig in seen:
            continue
        seen.add(sig)
        topics.append(clipped)
    if not topics:
        last_line = re.sub(r"\s+", " ", str(rows[-1]["text"] or "")).strip()[:120]
        return f"{len(rows)} msgs (last: {last_line})" if last_line else f"{len(rows)} msgs"
    picked = topics[-5:]
    tags: list[str] = []
    if did_find:
        tags.append("web search")
    if did_note:
        tags.append("saved note")
    tag_str = f" [{', '.join(tags)}]" if tags else ""
    summary = f"{len(rows)} msgs{tag_str} — Doc discussed: " + " | ".join(f'"{t}"' for t in picked)
    return summary[:480]


def _rebuild_recaps_for_days(conn: sqlite3.Connection, days: set[str]):
    if not days:
        return
    now_str = now_iso()
    for day in sorted(d for d in days if d):
        rows = conn.execute(
            "SELECT role, text, time_iso FROM chat_messages WHERE local_day = ? ORDER BY time_iso ASC, id ASC",
            (day,),
        ).fetchall()
        if not rows:
            continue
        recap = _build_day_recap_text(rows)
        conn.execute(
            """
            INSERT INTO daily_recaps(local_day, turn_count, recap, updated_at)
            VALUES(?, ?, ?, ?)
            ON CONFLICT(local_day) DO UPDATE SET
                turn_count = excluded.turn_count,
                recap = excluded.recap,
                updated_at = excluded.updated_at
            """,
            (day, len(rows), recap, now_str),
        )


def _export_daily_recaps_json(conn: sqlite3.Connection):
    try:
        rows = conn.execute(
            "SELECT local_day, turn_count, recap, updated_at FROM daily_recaps ORDER BY local_day DESC LIMIT 60"
        ).fetchall()
        payload = [
            {
                "day": r["local_day"],
                "turnCount": r["turn_count"],
                "recap": r["recap"],
                "updatedAt": r["updated_at"],
            }
            for r in rows
        ]
        _write_json_safe(get_daily_recaps_path(), payload)
    except Exception:
        pass


def sync_memory_index(force: bool = False):
    """Incrementally syncs chat_history.json and chat_history_backup.json into SQLite only when files change."""
    with _memory_db_lock:
        conn = None
        try:
            conn = _open_memory_db()
            sources = [
                ("backup", get_chat_backup_path()),
                ("live", get_chat_history_path()),
            ]
            touched_days: set[str] = set()
            inserted_any = False
            for src_name, path in sources:
                if not os.path.isfile(path):
                    continue
                st = os.stat(path)
                sig = f"{int(st.st_mtime_ns)}:{int(st.st_size)}"
                meta_key = f"sig_{src_name}"
                row = conn.execute("SELECT value FROM sync_meta WHERE key = ?", (meta_key,)).fetchone()
                if not force and row and row["value"] == sig:
                    continue
                items = _read_json_safe(path, list) or []
                batch: list[tuple[str, str, str, str, str, str]] = []
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    role = item.get("role")
                    txt = str(item.get("text") or "").strip()
                    if role not in ("user", "model") or not txt or txt.startswith("[Oops:"):
                        continue
                    t_iso = str(item.get("time") or "").strip()
                    dt = _parse_local_dt(t_iso)
                    day_key = dt.strftime("%Y-%m-%d") if dt else "undated"
                    dedup_key = _make_chat_dedup_key(role, t_iso, txt)
                    batch.append((dedup_key, role, txt[:4000], t_iso, day_key, src_name))
                if batch:
                    before = conn.total_changes
                    conn.executemany(
                        """
                        INSERT OR IGNORE INTO chat_messages(dedup_key, role, text, time_iso, local_day, source)
                        VALUES(?, ?, ?, ?, ?, ?)
                        """,
                        batch,
                    )
                    if conn.total_changes > before:
                        inserted_any = True
                        for b in batch:
                            if b[4] != "undated":
                                touched_days.add(b[4])
                conn.execute(
                    "INSERT INTO sync_meta(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (meta_key, sig),
                )
            if touched_days:
                _rebuild_recaps_for_days(conn, touched_days)
            conn.commit()
            if inserted_any or not os.path.isfile(get_daily_recaps_path()):
                _export_daily_recaps_json(conn)
        except Exception:
            pass
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass


def index_chat_entries(entries: list[dict], source: str = "live"):
    """Fast O(1)-ish incremental insert for new chat turns right as they happen."""
    if not entries:
        return
    with _memory_db_lock:
        conn = None
        try:
            conn = _open_memory_db()
            touched_days: set[str] = set()
            inserted = False
            for item in entries:
                if not isinstance(item, dict):
                    continue
                role = item.get("role")
                txt = str(item.get("text") or "").strip()
                if role not in ("user", "model") or not txt or txt.startswith("[Oops:"):
                    continue
                t_iso = str(item.get("time") or now_iso()).strip()
                dt = _parse_local_dt(t_iso) or datetime.now().astimezone()
                day_key = dt.strftime("%Y-%m-%d")
                dedup_key = _make_chat_dedup_key(role, t_iso, txt)
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO chat_messages(dedup_key, role, text, time_iso, local_day, source)
                    VALUES(?, ?, ?, ?, ?, ?)
                    """,
                    (dedup_key, role, txt[:4000], t_iso, day_key, source),
                )
                if cur.rowcount and cur.rowcount > 0:
                    inserted = True
                    touched_days.add(day_key)
            if inserted:
                live_p = get_chat_history_path()
                if os.path.isfile(live_p):
                    st = os.stat(live_p)
                    sig = f"{int(st.st_mtime_ns)}:{int(st.st_size)}"
                    conn.execute(
                        "INSERT INTO sync_meta(key, value) VALUES('sig_live', ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                        (sig,),
                    )
                _rebuild_recaps_for_days(conn, touched_days)
                conn.commit()
                _export_daily_recaps_json(conn)
            else:
                conn.commit()
        except Exception:
            pass
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass


def cache_web_search_results(query: str, sources: list[dict]):
    """Saves 'find' web search results into SQLite so Desktop Ada remembers prior lookups across sessions."""
    if not sources:
        return
    clean_q = re.sub(r"\s+", " ", str(query or "")).strip()[:220]
    ts = now_iso()
    day_key = datetime.now().astimezone().strftime("%Y-%m-%d")
    with _memory_db_lock:
        conn = None
        try:
            conn = _open_memory_db()
            for s in sources[:8]:
                if not isinstance(s, dict):
                    continue
                url = str(s.get("url") or "").strip()[:600]
                if not url.startswith(("https://", "http://")):
                    continue
                title = re.sub(r"\s+", " ", str(s.get("title") or url)).strip()[:160]
                snippet = re.sub(r"\s+", " ", str(s.get("snippet") or "")).strip()[:500]
                excerpt = re.sub(r"\s+", " ", str(s.get("excerpt") or "")).strip()[:900]
                conn.execute(
                    """
                    INSERT INTO search_cache(url, query, title, snippet, excerpt, saved_at, local_day)
                    VALUES(?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(url) DO UPDATE SET
                        query = excluded.query,
                        title = excluded.title,
                        snippet = excluded.snippet,
                        excerpt = CASE WHEN length(excluded.excerpt) > 0 THEN excluded.excerpt ELSE search_cache.excerpt END,
                        saved_at = excluded.saved_at,
                        local_day = excluded.local_day
                    """,
                    (url, clean_q, title, snippet, excerpt, ts, day_key),
                )
            conn.commit()
        except Exception:
            pass
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass


def search_cached_web_results(query: str, limit: int = 3) -> list[dict]:
    """Fast SQLite lookup over past 'find' web search results (zero network, <3 ms)."""
    tokens = _extract_query_tokens(query, max_tokens=6)
    if not tokens:
        return []
    with _memory_db_lock:
        conn = None
        try:
            conn = _open_memory_db()
            rows: list[sqlite3.Row] = []
            if _MEMORY_FTS5_AVAILABLE:
                fts_q = " OR ".join(f'"{t}"' for t in tokens)
                try:
                    rows = conn.execute(
                        """
                        SELECT sc.url, sc.query, sc.title, sc.snippet, sc.excerpt, sc.saved_at, sc.local_day
                        FROM search_fts f
                        JOIN search_cache sc ON sc.id = f.rowid
                        WHERE search_fts MATCH ?
                        ORDER BY bm25(search_fts), sc.id DESC
                        LIMIT ?
                        """,
                        (fts_q, limit),
                    ).fetchall()
                except sqlite3.OperationalError:
                    rows = []
            if not rows:
                clauses = " OR ".join("(lower(query) LIKE ? OR lower(title) LIKE ? OR lower(snippet) LIKE ?)" for _ in tokens)
                params: list[str] = []
                for t in tokens:
                    like = f"%{t}%"
                    params.extend([like, like, like])
                params.append(str(limit))
                rows = conn.execute(
                    f"SELECT url, query, title, snippet, excerpt, saved_at, local_day FROM search_cache WHERE {clauses} ORDER BY id DESC LIMIT ?",
                    params,
                ).fetchall()
            out: list[dict] = []
            for r in rows:
                out.append({
                    "url": str(r["url"] or ""),
                    "query": str(r["query"] or ""),
                    "title": str(r["title"] or ""),
                    "snippet": str(r["snippet"] or ""),
                    "excerpt": str(r["excerpt"] or ""),
                    "savedAt": str(r["saved_at"] or ""),
                    "dayLabel": _format_day_label(str(r["local_day"] or "")),
                })
            return out
        except Exception:
            return []
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass


def _extract_date_recall_days(query: str, now_dt: datetime | None = None) -> list[str]:
    low = (query or "").lower()
    now_local = now_dt or datetime.now().astimezone()
    days: list[str] = []

    def _add_offset(offset_days: int):
        dk = (now_local - timedelta(days=offset_days)).strftime("%Y-%m-%d")
        if dk not in days:
            days.append(dk)

    if re.search(r"\b(?:day before yesterday|two days ago|2 days ago)\b", low):
        _add_offset(2)
    if re.search(r"\b(?:yesterday|last night)\b", low):
        _add_offset(1)
    if re.search(r"\b(?:today|this morning|earlier today)\b", low):
        _add_offset(0)
    if re.search(r"\b(?:last few days|past few days|this week|catch me up|recap)\b", low):
        for off in (2, 1, 0):
            _add_offset(off)
    return days


def build_daily_recaps_prompt(query: str) -> str:
    """Returns compact daily recaps (yesterday/today always ~2 lines) + timestamped slice when Doc asks about a specific day."""
    sync_memory_index(force=False)
    target_days = _extract_date_recall_days(query)
    now_local = datetime.now().astimezone()
    default_days = [
        (now_local - timedelta(days=1)).strftime("%Y-%m-%d"),
        now_local.strftime("%Y-%m-%d"),
    ]
    recap_days = target_days if target_days else default_days

    with _memory_db_lock:
        conn = None
        try:
            conn = _open_memory_db()
            lines: list[str] = []
            placeholders = ",".join("?" for _ in recap_days)
            recap_rows = conn.execute(
                f"SELECT local_day, recap FROM daily_recaps WHERE local_day IN ({placeholders}) ORDER BY local_day ASC",
                recap_days,
            ).fetchall()
            if recap_rows:
                lines.append("[Compact Daily Recaps]:")
                for r in recap_rows:
                    lines.append(f"- {_format_day_label(r['local_day'])}: {r['recap']}")

            if target_days:
                msg_rows = conn.execute(
                    f"""
                    SELECT role, text, time_iso, local_day
                    FROM chat_messages
                    WHERE local_day IN ({placeholders})
                    ORDER BY time_iso DESC, id DESC
                    LIMIT 10
                    """,
                    target_days,
                ).fetchall()
                if msg_rows:
                    msg_rows = list(reversed(msg_rows))
                    lines.append("\n[Actual Timestamped Turns From That Day]:")
                    for mr in msg_rows:
                        ts_lbl = _format_short_local_ts(mr["time_iso"]) or mr["local_day"]
                        who = "Doc" if mr["role"] == "user" else "Ada"
                        snip = re.sub(r"\s+", " ", str(mr["text"] or "")).strip()[:220]
                        lines.append(f"- [{ts_lbl}] {who}: {snip}")
            return "\n".join(lines)
        except Exception:
            return ""
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass


def search_local_chat_archive(query: str, live_history: list[dict] | None = None, limit: int = 4) -> list[dict]:
    """Fast SQLite FTS5 paired-turn recall across ALL saved local chats (falls back to JSON scan if SQLite errors)."""
    tokens = _extract_query_tokens(query, max_tokens=8)
    if not tokens:
        return []
    sync_memory_index(force=False)

    recent_sigs = {
        re.sub(r"\s+", " ", str(h.get("text") or "")).strip().lower()[:180]
        for h in (live_history or [])[-24:]
    }

    with _memory_db_lock:
        conn = None
        try:
            conn = _open_memory_db()
            matched_rows: list[sqlite3.Row] = []
            if _MEMORY_FTS5_AVAILABLE:
                fts_q = " OR ".join(f'"{t}"' for t in tokens)
                try:
                    matched_rows = conn.execute(
                        """
                        SELECT m.id, m.role, m.text, m.time_iso, m.local_day
                        FROM chat_fts f
                        JOIN chat_messages m ON m.id = f.rowid
                        WHERE chat_fts MATCH ?
                        ORDER BY bm25(chat_fts), m.id DESC
                        LIMIT ?
                        """,
                        (fts_q, max(limit * 4, 12)),
                    ).fetchall()
                except sqlite3.OperationalError:
                    matched_rows = []
            if not matched_rows:
                clauses = " OR ".join("lower(text) LIKE ?" for _ in tokens)
                params = [f"%{t}%" for t in tokens] + [str(max(limit * 4, 12))]
                matched_rows = conn.execute(
                    f"SELECT id, role, text, time_iso, local_day FROM chat_messages WHERE {clauses} ORDER BY id DESC LIMIT ?",
                    params,
                ).fetchall()

            results: list[dict] = []
            seen_txt: set[str] = set()
            for r in matched_rows:
                clean = re.sub(r"\s+", " ", str(r["text"] or "")).strip()[:240]
                sig = clean.lower()[:180]
                if not clean or len(clean) < 8 or sig in seen_txt or sig in recent_sigs:
                    continue
                seen_txt.add(sig)
                entry = {
                    "role": str(r["role"] or "user"),
                    "text": clean,
                    "time": str(r["time_iso"] or ""),
                    "label": _format_short_local_ts(str(r["time_iso"] or "")) or str(r["local_day"] or ""),
                    "reply": "",
                }
                # Pair user hits with Ada's immediate reply so context isn't cut in half
                if entry["role"] == "user":
                    nxt = conn.execute(
                        "SELECT role, text FROM chat_messages WHERE id = ?",
                        (int(r["id"]) + 1,),
                    ).fetchone()
                    if nxt and nxt["role"] == "model":
                        entry["reply"] = re.sub(r"\s+", " ", str(nxt["text"] or "")).strip()[:220]
                results.append(entry)
                if len(results) >= limit:
                    break
            return results
        except Exception:
            return []
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass


def _frame_change_score(before_jpeg: bytes, after_jpeg: bytes) -> float:
    """Returns 0..100 mean grayscale pixel difference between two frames (fast, pure Pillow)."""
    try:
        img_a = Image.open(io.BytesIO(before_jpeg)).convert("L").resize((64, 36), Image.Resampling.BILINEAR)
        img_b = Image.open(io.BytesIO(after_jpeg)).convert("L").resize((64, 36), Image.Resampling.BILINEAR)
        px_a = list(img_a.getdata())
        px_b = list(img_b.getdata())
        if not px_a or len(px_a) != len(px_b):
            return 0.0
        total_diff = sum(abs(a - b) for a, b in zip(px_a, px_b))
        return round((total_diff / (len(px_a) * 255.0)) * 100.0, 2)
    except Exception:
        return 0.0


def _make_cua_action_key(step: dict) -> str:
    action = str(step.get("action") or "wait").strip().lower()
    if action in ("press_key", "hold_key"):
        key = normalize_key(str(step.get("key") or ""))
        return f"{action}:{key}" if key else action
    if action == "hotkey":
        keys = [normalize_key(str(k)) for k in (step.get("keys") or []) if str(k).strip()]
        return f"hotkey:{'+'.join(keys[:3])}" if keys else "hotkey"
    if action in ("click", "double_click", "right_click", "move", "drag"):
        nx = _to_coord(step.get("x"))
        ny = _to_coord(step.get("y"))
        if nx is not None and ny is not None:
            gx = int(round(max(0.0, min(1000.0, nx)) / 50.0) * 50)
            gy = int(round(max(0.0, min(1000.0, ny)) / 50.0) * 50)
            return f"{action}:{gx},{gy}"
    return action


def record_cua_outcome(profile: str, step: dict, executed: bool, change_pct: float) -> float | None:
    """Updates persistent per-profile EMA reward score from real screen changes."""
    action = str(step.get("action") or "wait").strip().lower()
    if action in ("wait", "done", "ask_help", "need_help", "help", "pause"):
        return None
    if not executed:
        reward = -1.0
        win, fail = 0, 1
    elif change_pct >= 1.8:
        reward = 1.0
        win, fail = 1, 0
    elif change_pct >= 0.5:
        reward = 0.25
        win, fail = 0, 0
    else:
        reward = -0.6
        win, fail = 0, 1

    action_key = _make_cua_action_key(step)
    prof = str(profile or "generic").strip().lower()[:40] or "generic"
    ts = now_iso()
    with _memory_db_lock:
        conn = None
        try:
            conn = _open_memory_db()
            row = conn.execute(
                "SELECT attempts, wins, fails, avg_change, ema_reward FROM cua_action_scores WHERE profile = ? AND action_key = ?",
                (prof, action_key),
            ).fetchone()
            if row:
                att = int(row["attempts"]) + 1
                wins = int(row["wins"]) + win
                fails = int(row["fails"]) + fail
                avg_chg = ((float(row["avg_change"]) * (att - 1)) + float(change_pct)) / att
                ema = (float(row["ema_reward"]) * 0.65) + (reward * 0.35)
            else:
                att, wins, fails = 1, win, fail
                avg_chg = float(change_pct)
                ema = reward
            conn.execute(
                """
                INSERT INTO cua_action_scores(profile, action_key, attempts, wins, fails, avg_change, ema_reward, last_used)
                VALUES(?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(profile, action_key) DO UPDATE SET
                    attempts = excluded.attempts,
                    wins = excluded.wins,
                    fails = excluded.fails,
                    avg_change = excluded.avg_change,
                    ema_reward = excluded.ema_reward,
                    last_used = excluded.last_used
                """,
                (prof, action_key, att, wins, fails, round(avg_chg, 2), round(ema, 3), ts),
            )
            conn.commit()
        except Exception:
            pass
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
    return reward


def format_cua_learning_prompt(profile: str) -> str:
    """Builds compact proven/dead action hints from saved CUA screen-change rewards."""
    prof = str(profile or "generic").strip().lower()[:40] or "generic"
    with _memory_db_lock:
        conn = None
        try:
            conn = _open_memory_db()
            good = conn.execute(
                """
                SELECT action_key, attempts, wins, ema_reward
                FROM cua_action_scores
                WHERE profile = ? AND attempts >= 1 AND ema_reward >= 0.25
                ORDER BY ema_reward DESC, wins DESC
                LIMIT 5
                """,
                (prof,),
            ).fetchall()
            bad = conn.execute(
                """
                SELECT action_key, attempts, fails, ema_reward
                FROM cua_action_scores
                WHERE profile = ? AND attempts >= 2 AND ema_reward <= -0.25
                ORDER BY ema_reward ASC, fails DESC
                LIMIT 5
                """,
                (prof,),
            ).fetchall()
            lines = []
            if good:
                lines.append(
                    "Proven working inputs: "
                    + ", ".join(
                        f"{r['action_key']} (score {r['ema_reward']:+.2f}, {int(round(100 * r['wins'] / max(1, r['attempts'])))}% hit)"
                        for r in good
                    )
                )
            if bad:
                lines.append(
                    "Avoid dead/no-effect inputs: "
                    + ", ".join(
                        f"{r['action_key']} (score {r['ema_reward']:+.2f}, {r['fails']}/{r['attempts']} dead)"
                        for r in bad
                    )
                )
            if not lines:
                return ""
            return f"\nLearned Action Rewards on '{prof}' (measured from real screen changes):\n- " + "\n- ".join(lines) + "\n"
        except Exception:
            return ""
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass


def find_llama_cpp_win_asset(prefer_gpu: bool = True) -> tuple[str, str, str]:
    resp = requests.get(
        LLAMA_CPP_RELEASES_API,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "AdaDesktop"},
        timeout=15,
    )
    resp.raise_for_status()
    releases = resp.json()
    if not isinstance(releases, list):
        raise RuntimeError("Unexpected GitHub releases response format.")
    for rel in releases:
        if not isinstance(rel, dict) or rel.get("draft"):
            continue
        tag = str(rel.get("tag_name") or "")
        vulkan_hit = None
        cpu_hit = None
        for asset in rel.get("assets") or []:
            name = str(asset.get("name") or "")
            dl = str(asset.get("browser_download_url") or "")
            low = name.lower()
            if not dl:
                continue
            if low.endswith("bin-win-vulkan-x64.zip") and vulkan_hit is None:
                vulkan_hit = (tag, name, dl)
            elif low.endswith("bin-win-cpu-x64.zip") and cpu_hit is None:
                cpu_hit = (tag, name, dl)
        if prefer_gpu and vulkan_hit is not None:
            return vulkan_hit
        if cpu_hit is not None:
            return cpu_hit
    raise RuntimeError("Could not find a Windows x64 release asset on ggml-org/llama.cpp.")


def find_llama_cpp_win_cpu_asset() -> tuple[str, str, str]:
    return find_llama_cpp_win_asset(prefer_gpu=False)


def download_file_atomic(url: str, dest_path: str, progress_cb=None, cancel_event: threading.Event | None = None):
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    part_path = f"{dest_path}.part"
    try:
        with requests.get(url, stream=True, timeout=(15, 60), headers={"User-Agent": "AdaDesktop"}) as resp:
            resp.raise_for_status()
            total = int(resp.headers.get("Content-Length") or 0)
            downloaded = 0
            last_report = 0.0
            with open(part_path, "wb") as f:
                for chunk in resp.iter_content(chunk_size=1024 * 512):
                    if cancel_event is not None and cancel_event.is_set():
                        raise RuntimeError("Download cancelled.")
                    if not chunk:
                        continue
                    f.write(chunk)
                    downloaded += len(chunk)
                    now_t = time.monotonic()
                    if progress_cb and ((now_t - last_report) >= 0.2 or (total and downloaded >= total)):
                        last_report = now_t
                        progress_cb(downloaded, total)
        os.replace(part_path, dest_path)
    except Exception:
        try:
            if os.path.exists(part_path):
                os.remove(part_path)
        except Exception:
            pass
        raise


def install_llama_server_from_zip(zip_path: str, engine_dir: str) -> str:
    os.makedirs(engine_dir, exist_ok=True)
    extracted_server = ""
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            base = os.path.basename(info.filename)
            if not base:
                continue
            low = base.lower()
            if not (low.endswith(".exe") or low.endswith(".dll")):
                continue
            out_path = os.path.join(engine_dir, base)
            with zf.open(info, "r") as src, open(out_path, "wb") as dst:
                shutil.copyfileobj(src, dst)
            if low == "llama-server.exe":
                extracted_server = out_path
    exe_path = extracted_server or os.path.join(engine_dir, "llama-server.exe")
    if not os.path.isfile(exe_path):
        raise RuntimeError("Zip did not contain llama-server.exe.")
    return exe_path


class LocalSLMEngine:
    """Manages an on-demand llama-server.exe process (Vulkan GPU VRAM + System RAM, or CPU-only) with idle auto-sleep."""

    def __init__(self):
        self._lock = threading.Lock()
        self._proc: subprocess.Popen | None = None
        self._log_file = None
        self._loaded_model = ""
        self._loaded_mmproj = ""
        self._loaded_port = 18432
        self._loaded_gpu_pct = 0
        self._loaded_gpu_layers = 0
        self._loaded_total_layers = 0
        self._loaded_device = ""
        self._last_used_t = 0.0
        self._help_cache: dict[tuple[str, float], str] = {}
        self._dev_cache: dict[tuple[str, float, bool], list[tuple[str, str]]] = {}
        atexit.register(self.stop)

    @staticmethod
    def recommended_cpu_threads() -> int:
        return max(2, min(6, (os.cpu_count() or 4) // 2))

    def _probe_help_text(self, exe_path: str) -> str:
        try:
            mtime = os.path.getmtime(exe_path)
        except Exception:
            mtime = 0.0
        key = (exe_path, mtime)
        if key in self._help_cache:
            return self._help_cache[key]
        help_txt = ""
        try:
            creationflags = 0x08000000 if sys.platform == "win32" else 0
            res = subprocess.run(
                [exe_path, "--help"],
                cwd=os.path.dirname(exe_path),
                capture_output=True,
                text=True,
                timeout=8,
                creationflags=creationflags,
            )
            help_txt = f"{res.stdout or ''}\n{res.stderr or ''}"
        except Exception:
            help_txt = ""
        self._help_cache[key] = help_txt
        return help_txt

    def detect_vulkan_devices(self, exe_path: str | None = None) -> list[tuple[str, str]]:
        """Returns [(device_id, description), ...] ONLY when real Vulkan GPU runtime DLLs + hardware exist."""
        target = exe_path or get_slm_server_exe_path()
        if not target or not os.path.isfile(target):
            return []
        engine_dir = os.path.dirname(target)
        has_vk_dll = os.path.isfile(os.path.join(engine_dir, "ggml-vulkan.dll"))
        if not has_vk_dll:
            return []
        try:
            mtime = os.path.getmtime(target)
        except Exception:
            mtime = 0.0
        cache_key = (target, mtime, has_vk_dll)
        if cache_key in self._dev_cache:
            return self._dev_cache[cache_key]
        devices: list[tuple[str, str]] = []
        try:
            creationflags = 0x08000000 if sys.platform == "win32" else 0
            res = subprocess.run(
                [target, "--list-devices"],
                cwd=engine_dir,
                capture_output=True,
                text=True,
                timeout=10,
                creationflags=creationflags,
            )
            raw_out = f"{res.stdout or ''}\n{res.stderr or ''}"
            for line in raw_out.splitlines():
                m = re.match(r"^\s*(Vulkan\d+)\s*:\s*(.+?)\s*$", line, re.IGNORECASE)
                if m:
                    dev_id, desc = m.group(1), m.group(2)
                    low = desc.lower()
                    if any(sw in low for sw in ("llvmpipe", "microsoft basic render", "swiftshader")):
                        continue
                    devices.append((dev_id, desc))
        except Exception:
            pass
        # Prefer discrete GPUs (RX / Radeon / GeForce / Arc) over integrated UMA graphics.
        devices.sort(
            key=lambda item: (
                0
                if any(tok in item[1].lower() for tok in ("rx ", "radeon rx", "geforce", "rtx", "gtx", "arc "))
                and "uma" not in item[1].lower()
                else 1
            )
        )
        self._dev_cache[cache_key] = devices
        return devices

    def supports_gpu(self, exe_path: str | None = None) -> bool:
        target = exe_path or get_slm_server_exe_path()
        if not target or not os.path.isfile(target):
            return False
        engine_dir = os.path.dirname(target)
        if not os.path.isfile(os.path.join(engine_dir, "ggml-vulkan.dll")):
            return False
        devs = self.detect_vulkan_devices(target)
        return len(devs) > 0

    @classmethod
    def build_command(
        cls,
        exe_path: str,
        model_path: str,
        port: int,
        mmproj_path: str = "",
        help_text: str = "",
        gpu_layers: int = 0,
        vulkan_device: str = "",
    ) -> list[str]:
        threads = cls.recommended_cpu_threads()
        cmd = [
            exe_path,
            "-m", model_path,
            "--host", "127.0.0.1",
            "--port", str(int(port)),
            "-c", "4096",
            "--threads", str(threads),
        ]
        if "--threads-batch" in help_text or not help_text:
            cmd.extend(["--threads-batch", str(threads)])
        if "--jinja" in help_text:
            cmd.append("--jinja")
        has_ngl = ("--n-gpu-layers" in help_text) or ("-ngl" in help_text)
        if help_text and has_ngl:
            cmd.extend(["-ngl", str(max(0, int(gpu_layers)))])
        if gpu_layers > 0 and vulkan_device and ("--device" in help_text or "-dev" in help_text):
            cmd.extend(["--device", vulkan_device])
        if gpu_layers > 0 and "--flash-attn" in help_text:
            cmd.extend(["-fa", "on"])
        if "--reasoning-budget" in help_text:
            cmd.extend(["--reasoning-budget", "0"])
        if "--reasoning-format" in help_text:
            cmd.extend(["--reasoning-format", "none"])
        if mmproj_path and os.path.isfile(mmproj_path):
            cmd.extend(["--mmproj", mmproj_path])
            # Keep vision projector in System RAM so GPU VRAM stays within budget.
            if help_text and "--no-mmproj-offload" in help_text:
                cmd.append("--no-mmproj-offload")
        return cmd

    @staticmethod
    def _strip_rejected_flag(cmd: list[str], error_tail: str) -> list[str] | None:
        m = re.search(r"(?:invalid|unknown)\s+argument:\s*([^\s\r\n]+)", error_tail or "", re.IGNORECASE)
        if not m:
            return None
        bad_flag = m.group(1).strip()
        if bad_flag not in cmd:
            return None
        idx = cmd.index(bad_flag)
        flags_with_value = {
            "-ngl", "--ngl", "--n-gpu-layers", "--gpu-layers",
            "--threads-batch", "--device", "-dev", "-fa", "--flash-attn",
            "--reasoning-budget", "--reasoning", "--reasoning-format",
        }
        new_cmd = list(cmd)
        if bad_flag in flags_with_value and idx + 1 < len(new_cmd) and not str(new_cmd[idx + 1]).startswith("-"):
            del new_cmd[idx:idx + 2]
        else:
            del new_cmd[idx:idx + 1]
        return new_cmd if len(new_cmd) < len(cmd) else None

    @staticmethod
    def _force_cpu_ngl(cmd: list[str]) -> list[str] | None:
        if "-ngl" not in cmd:
            return None
        idx = cmd.index("-ngl")
        if idx + 1 < len(cmd) and cmd[idx + 1] != "0":
            out = list(cmd)
            out[idx + 1] = "0"
            for opt in ("--device", "-fa"):
                if opt in out:
                    oi = out.index(opt)
                    if oi + 1 < len(out) and not str(out[oi + 1]).startswith("-"):
                        del out[oi:oi + 2]
                    else:
                        del out[oi:oi + 1]
            return out
        return None

    def is_running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def status_summary(self) -> str:
        if self.is_running():
            model_name = os.path.basename(self._loaded_model) if self._loaded_model else "model"
            vis = "+Vision" if self._loaded_mmproj else "Text"
            if self._loaded_gpu_layers > 0:
                dev = f" on {self._loaded_device}" if self._loaded_device else ""
                lay = f"{self._loaded_gpu_layers}/{self._loaded_total_layers}" if self._loaded_total_layers else str(self._loaded_gpu_layers)
                hw = f"{self._loaded_gpu_pct}% GPU ({lay} layers{dev}) + RAM"
            else:
                hw = f"0 MB VRAM · {self.recommended_cpu_threads()} CPU threads"
            return f"Awake ({vis} · {hw} · {model_name})"
        return "Asleep (0 MB RAM · 0 MB VRAM)"

    def unload_if_idle(self, idle_seconds: float = 480.0) -> bool:
        if self.is_running() and self._last_used_t > 0.0 and (time.monotonic() - self._last_used_t) >= idle_seconds:
            self.stop()
            return True
        return False

    def stop(self):
        with self._lock:
            proc = self._proc
            self._proc = None
            self._loaded_model = ""
            self._loaded_mmproj = ""
            self._loaded_gpu_pct = 0
            self._loaded_gpu_layers = 0
            self._loaded_total_layers = 0
            self._loaded_device = ""
            self._last_used_t = 0.0
            if proc is not None:
                try:
                    if proc.poll() is None:
                        proc.terminate()
                        proc.wait(timeout=3.0)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
            if self._log_file is not None:
                try:
                    self._log_file.close()
                except Exception:
                    pass
                self._log_file = None

    def ensure_running(self, settings: dict | None = None) -> str:
        cfg = settings if isinstance(settings, dict) else load_slm_settings()
        custom_url = _normalize_openai_base_url(cfg.get("custom_url") or "")
        if custom_url:
            return custom_url

        exe_path = get_slm_server_exe_path()
        model_path = resolve_slm_model_path(cfg)
        mmproj_path = resolve_slm_mmproj_path(cfg, model_path)
        if not os.path.isfile(exe_path) or not model_path or not os.path.isfile(model_path):
            raise FileNotFoundError("SLM_NOT_INSTALLED")

        port = int(cfg.get("port") or 18432)
        base_url = f"http://127.0.0.1:{port}"
        help_text = self._probe_help_text(exe_path)
        gpu_pct = max(0, min(100, int(cfg.get("gpu_offload_pct", 50))))
        preset_layers = SLM_PRESET_MODELS.get(cfg.get("model_preset") or "", {}).get("layers", 35)
        total_layers = read_gguf_block_count(model_path, fallback_layers=preset_layers)
        vk_devices = self.detect_vulkan_devices(exe_path)
        gpu_supported = len(vk_devices) > 0
        vk_dev_id = vk_devices[0][0] if vk_devices else ""
        if gpu_pct > 0 and gpu_supported:
            gpu_layers = total_layers if gpu_pct >= 100 else max(1, round(total_layers * (gpu_pct / 100.0)))
            eff_gpu_pct = gpu_pct
        else:
            gpu_layers = 0
            eff_gpu_pct = 0

        cmd = self.build_command(
            exe_path,
            model_path,
            port,
            mmproj_path=mmproj_path,
            help_text=help_text,
            gpu_layers=gpu_layers,
            vulkan_device=vk_dev_id,
        )
        log_path = os.path.join(get_slm_engine_dir(), "llama-server.log")
        creationflags = 0x08000000 if sys.platform == "win32" else 0

        for attempt in range(4):
            with self._lock:
                if (
                    attempt == 0
                    and self.is_running()
                    and self._loaded_model == model_path
                    and self._loaded_mmproj == mmproj_path
                    and self._loaded_port == port
                    and self._loaded_gpu_layers == gpu_layers
                ):
                    try:
                        h = requests.get(f"{base_url}/health", timeout=1.5)
                        if h.status_code == 200:
                            self._last_used_t = time.monotonic()
                            return base_url
                    except Exception:
                        pass

                if self._proc is not None:
                    try:
                        if self._proc.poll() is None:
                            self._proc.terminate()
                            self._proc.wait(timeout=2.5)
                    except Exception:
                        try:
                            self._proc.kill()
                        except Exception:
                            pass
                    self._proc = None
                if self._log_file is not None:
                    try:
                        self._log_file.close()
                    except Exception:
                        pass
                    self._log_file = None

                try:
                    self._log_file = open(log_path, "w", encoding="utf-8", errors="replace")
                except Exception:
                    self._log_file = None

                self._proc = subprocess.Popen(
                    cmd,
                    cwd=os.path.dirname(exe_path),
                    stdout=subprocess.DEVNULL,
                    stderr=self._log_file if self._log_file is not None else subprocess.DEVNULL,
                    creationflags=creationflags,
                )
                self._loaded_model = model_path
                self._loaded_mmproj = mmproj_path
                self._loaded_port = port
                self._loaded_gpu_pct = eff_gpu_pct
                self._loaded_gpu_layers = gpu_layers
                self._loaded_total_layers = total_layers
                self._loaded_device = vk_dev_id if gpu_layers > 0 else ""
                self._last_used_t = time.monotonic()

            deadline = time.monotonic() + 45.0
            last_err = ""
            exited_tail = ""
            while time.monotonic() < deadline:
                proc = self._proc
                if proc is None or proc.poll() is not None:
                    try:
                        if os.path.isfile(log_path):
                            with open(log_path, "r", encoding="utf-8", errors="replace") as lf:
                                exited_tail = lf.read()[-320:].strip()
                    except Exception:
                        pass
                    break
                try:
                    h = requests.get(f"{base_url}/health", timeout=1.5)
                    if h.status_code == 200:
                        self._last_used_t = time.monotonic()
                        return base_url
                except Exception as err:
                    last_err = str(err)
                time.sleep(0.45)
            else:
                self.stop()
                raise RuntimeError(f"Offline AI timed out warming up ({last_err or 'no health response'}).")

            stripped_cmd = self._strip_rejected_flag(cmd, exited_tail)
            if stripped_cmd is not None and attempt < 3:
                cmd = stripped_cmd
                continue
            cpu_fallback = self._force_cpu_ngl(cmd)
            if cpu_fallback is not None and attempt < 3:
                cmd = cpu_fallback
                gpu_layers = 0
                eff_gpu_pct = 0
                continue
            raise RuntimeError(f"llama-server exited unexpectedly: {exited_tail or 'unknown error'}")

        raise RuntimeError("llama-server could not start with compatible flags.")

    @staticmethod
    def _clean_local_reply(text: str) -> str:
        clean = str(text or "")
        clean = re.sub(r"<\|channel>thought.*?<channel\|>", "", clean, flags=re.IGNORECASE | re.DOTALL)
        clean = re.sub(r"<\|?thought\|?>.*?<\|?thought\|?>", "", clean, flags=re.IGNORECASE | re.DOTALL)
        clean = re.sub(r"<think>.*?</think>", "", clean, flags=re.IGNORECASE | re.DOTALL)
        clean = re.sub(r"(?:<\|channel>thought|<\|?thought\|?>|<think>).*$", "", clean, flags=re.IGNORECASE | re.DOTALL)
        clean = re.sub(r"<\|[^|>]+?\|?>", "", clean).strip()
        return clean

    @staticmethod
    def _normalize_slm_messages(messages: list[dict]) -> list[dict]:
        """Guarantees [optional system] followed by strictly alternating non-empty user/assistant turns."""
        sys_parts: list[str] = []
        turns: list[dict] = []

        def _merge_content(a, b):
            if isinstance(a, list) or isinstance(b, list):
                parts = []
                for item in (a, b):
                    if isinstance(item, list):
                        parts.extend(item)
                    elif str(item or "").strip():
                        parts.append({"type": "text", "text": str(item).strip()})
                return parts
            sa = str(a or "").strip()
            sb = str(b or "").strip()
            if sa == sb:
                return sa
            return f"{sa}\n{sb}".strip() if sa and sb else (sa or sb)

        for msg in (messages or []):
            if not isinstance(msg, dict):
                continue
            role = str(msg.get("role") or "").strip().lower()
            content = msg.get("content")
            if isinstance(content, str):
                content = content.strip()
                if not content:
                    continue
            elif isinstance(content, list):
                if not content:
                    continue
            else:
                continue

            if role == "system":
                if isinstance(content, str):
                    sys_parts.append(content)
                continue
            norm_role = "user" if role == "user" else "assistant"
            if not turns and norm_role != "user":
                continue
            if turns and turns[-1]["role"] == norm_role:
                turns[-1]["content"] = _merge_content(turns[-1]["content"], content)
            else:
                turns.append({"role": norm_role, "content": content})

        out: list[dict] = []
        if sys_parts:
            out.append({"role": "system", "content": "\n\n".join(sys_parts)})
        out.extend(turns)
        return out

    def _post_chat_payload(self, url: str, payload: dict) -> dict:
        resp = requests.post(url, json=payload, timeout=120)
        if resp.status_code in (400, 422) and (
            "chat_template_kwargs" in payload or "reasoning_budget" in payload
        ):
            fallback_payload = {
                k: v for k, v in payload.items() if k not in ("chat_template_kwargs", "reasoning_budget")
            }
            resp = requests.post(url, json=fallback_payload, timeout=120)
        resp.raise_for_status()
        return resp.json()

    @staticmethod
    def _fold_system_into_user(norm_msgs: list[dict]) -> list[dict]:
        """Moves system instructions into the first user turn for templates that reject role='system'."""
        sys_txt = "\n\n".join(
            str(m.get("content") or "").strip()
            for m in norm_msgs
            if m.get("role") == "system" and isinstance(m.get("content"), str)
        ).strip()
        out = [dict(m) for m in norm_msgs if m.get("role") != "system"]
        if sys_txt and out and out[0].get("role") == "user":
            first_c = out[0].get("content")
            if isinstance(first_c, list):
                out[0] = {
                    "role": "user",
                    "content": [{"type": "text", "text": f"[Instructions]\n{sys_txt}\n\n[Message]"}] + list(first_c),
                }
            else:
                out[0] = {
                    "role": "user",
                    "content": f"{sys_txt}\n\nDoc: {first_c}",
                }
        return out

    @staticmethod
    def _extract_msg_text(content) -> str:
        if isinstance(content, str):
            return content.strip()
        if isinstance(content, list):
            parts = []
            for p in content:
                if isinstance(p, dict) and p.get("type") == "text":
                    t = str(p.get("text") or "").strip()
                    if t:
                        parts.append(t)
            return "\n".join(parts).strip()
        return ""

    def chat_completion(self, base_url: str, messages: list[dict], max_tokens: int = 320, temperature: float = 0.7) -> str:
        self._last_used_t = time.monotonic()
        root_url = _normalize_openai_base_url(base_url)
        url = f"{root_url}/v1/chat/completions"
        norm_msgs = self._normalize_slm_messages(messages)
        if not any(m.get("role") == "user" for m in norm_msgs):
            raise RuntimeError("Offline AI needs a user message.")

        best_reasoning = ""
        best_raw = ""
        last_finish = ""
        last_comp_tokens = ""

        for attempt in range(2):
            if attempt == 0:
                cur_msgs = norm_msgs
                cur_max_tokens = max(320, max_tokens)
            else:
                cur_msgs = self._fold_system_into_user(norm_msgs)
                cur_max_tokens = max(512, max_tokens * 2)

            payload = {
                "model": "local-slm",
                "messages": cur_msgs,
                "temperature": temperature if attempt == 0 else min(0.55, temperature),
                "max_tokens": cur_max_tokens,
                "reasoning_budget": 0,
                "chat_template_kwargs": {"enable_thinking": False},
            }
            data = self._post_chat_payload(url, payload)
            self._last_used_t = time.monotonic()
            choices = data.get("choices") or []
            if not choices or not isinstance(choices[0], dict):
                raise RuntimeError("Offline AI returned no choices.")
            last_finish = str(choices[0].get("finish_reason") or "")
            usage = data.get("usage") or {}
            if isinstance(usage, dict) and "completion_tokens" in usage:
                last_comp_tokens = str(usage.get("completion_tokens"))

            msg_obj = choices[0].get("message") or {}
            raw_content = str(msg_obj.get("content") or "").strip()
            if raw_content and not best_raw:
                best_raw = raw_content
            content = self._clean_local_reply(raw_content)
            if content:
                return content

            reasoning = str(msg_obj.get("reasoning_content") or "").strip()
            if reasoning and not best_reasoning:
                best_reasoning = reasoning

        # Attempt 3: Raw /completion with pre-closed empty thought block so Gemma speaks immediately
        try:
            folded = self._fold_system_into_user(norm_msgs)
            prompt_lines = []
            for m in folded:
                txt = self._extract_msg_text(m.get("content"))
                if not txt:
                    continue
                if m.get("role") == "user":
                    prompt_lines.append(f"<|turn>user\n{txt}<turn|>")
                else:
                    prompt_lines.append(f"<|turn>model\n{txt}<turn|>")
            if prompt_lines:
                raw_prompt = "\n".join(prompt_lines) + "\n<|turn>model\n<|thought|>\n<thought|>\n"
                comp_resp = requests.post(
                    f"{root_url}/completion",
                    json={
                        "prompt": raw_prompt,
                        "n_predict": max(240, max_tokens),
                        "temperature": 0.65,
                        "stop": ["<turn|>", "<eos>", "<end_of_turn>", "<|turn>user"],
                    },
                    timeout=90,
                )
                if comp_resp.status_code == 200:
                    comp_data = comp_resp.json()
                    comp_txt = self._clean_local_reply(str(comp_data.get("content") or ""))
                    if comp_txt:
                        return comp_txt
        except Exception:
            pass

        if best_reasoning:
            lines = [ln.strip() for ln in best_reasoning.splitlines() if ln.strip()]
            if lines:
                return lines[-1][:400]
        if best_raw:
            stripped = re.sub(r"<\|[^|>]+?\|?>", " ", best_raw).strip()
            if stripped:
                return stripped[:400]
        diag = f" (finish={last_finish or '?'}, tokens={last_comp_tokens or '?'})"
        raise RuntimeError(f"Offline AI returned empty text{diag}.")



def sync_readable_history_txt(history: list[dict]):
    try:
        txt_body = _format_history_txt(history)
        with open(get_chat_txt_path(), "w", encoding="utf-8") as f:
            f.write(txt_body)
        _mirror_to_backup("chat_history.txt", raw_text=txt_body)
    except Exception:
        pass


def load_local_chat_history() -> list[dict]:
    data = _read_json_safe(get_chat_history_path(), list)
    if data is not None:
        out = []
        for item in data:
            if isinstance(item, dict) and item.get("role") in ("user", "model") and isinstance(item.get("text"), str):
                entry = {"role": item["role"], "text": item["text"][:4000]}
                if isinstance(item.get("time"), str) and item["time"].strip():
                    entry["time"] = item["time"].strip()
                out.append(entry)
        if out and not os.path.exists(get_chat_txt_path()):
            sync_readable_history_txt(out)
        return out
    return []


def save_local_chat_history(history: list[dict]):
    snapshot = list(history or [])
    if _write_json_safe(get_chat_history_path(), snapshot):
        _mirror_to_backup("chat_history.json", json_data=snapshot)
    sync_readable_history_txt(snapshot)
    if snapshot:
        index_chat_entries(snapshot[-4:], source="live")


def load_local_memories() -> list[str]:
    path = get_memories_path()
    with _memories_lock:
        data = _read_json_safe(path, list)
        if data is not None:
            return [str(m).strip()[:220] for m in data if str(m).strip()]
    return []


def append_local_memory(memory: str) -> bool:
    clean = re.sub(r"\s+", " ", (memory or "")).strip()[:220]
    if len(clean) < 6:
        return False
    path = get_memories_path()
    with _memories_lock:
        loaded = _read_json_safe(path, list)
        existing = [str(m).strip()[:220] for m in loaded if str(m).strip()] if loaded else []
        if any(m.lower() == clean.lower() for m in existing):
            return False
        existing.append(clean)
        if _write_json_safe(path, existing):
            _mirror_to_backup("memories.json", json_data=existing)
            return True
        return False


def remove_local_memory(index: int) -> bool:
    path = get_memories_path()
    with _memories_lock:
        loaded = _read_json_safe(path, list)
        if loaded is None or index < 0 or index >= len(loaded):
            return False
        loaded.pop(index)
        if _write_json_safe(path, loaded):
            _mirror_to_backup("memories.json", json_data=loaded)
            return True
        return False


def clear_local_memories():
    path = get_memories_path()
    with _memories_lock:
        if _write_json_safe(path, []):
            _mirror_to_backup("memories.json", json_data=[])


def _run_powershell_shortcut(ps_lines: list[str], expected_path: str) -> str:
    ps_cmd = "; ".join(ps_lines)
    res = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_cmd],
        capture_output=True,
        text=True,
        creationflags=0x08000000,
        timeout=12,
    )
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip() or res.stdout.strip() or "PowerShell shortcut creation failed.")
    if not os.path.exists(expected_path):
        raise RuntimeError(f"Shortcut was not created at {expected_path}")
    return expected_path


def create_windows_desktop_shortcut() -> str:
    if sys.platform != "win32":
        raise RuntimeError("Desktop shortcuts are supported on Windows.")
    desktop_dir = get_desktop_dir()
    lnk_path = os.path.join(desktop_dir, "Ada Desktop.lnk")
    script_path = os.path.abspath(__file__)
    work_dir = os.path.dirname(script_path)
    py_dir = os.path.dirname(sys.executable)
    pythonw = os.path.join(py_dir, "pythonw.exe")
    target = pythonw if os.path.exists(pythonw) else sys.executable
    icon_path = get_icon_path()

    def _ps_esc(val: str) -> str:
        return val.replace("'", "''")

    ps_lines = [
        "$ws = New-Object -ComObject WScript.Shell",
        f"$sc = $ws.CreateShortcut('{_ps_esc(lnk_path)}')",
        f"$sc.TargetPath = '{_ps_esc(target)}'",
        f"$sc.Arguments = '\"{_ps_esc(script_path)}\"'",
        f"$sc.WorkingDirectory = '{_ps_esc(work_dir)}'",
        "$sc.Description = 'Ada Desktop Companion'",
    ]
    if icon_path:
        ps_lines.append(f"$sc.IconLocation = '{_ps_esc(icon_path)},0'")
    ps_lines.append("$sc.Save()")
    return _run_powershell_shortcut(ps_lines, lnk_path)


def create_windows_folder_shortcut() -> str:
    if sys.platform != "win32":
        raise RuntimeError("Desktop shortcuts are supported on Windows.")
    ensure_local_data_files()
    desktop_dir = get_desktop_dir()
    lnk_path = os.path.join(desktop_dir, "Ada Data Folder.lnk")
    data_dir = get_data_dir()

    def _ps_esc(val: str) -> str:
        return val.replace("'", "''")

    ps_lines = [
        "$ws = New-Object -ComObject WScript.Shell",
        f"$sc = $ws.CreateShortcut('{_ps_esc(lnk_path)}')",
        f"$sc.TargetPath = '{_ps_esc(data_dir)}'",
        f"$sc.WorkingDirectory = '{_ps_esc(data_dir)}'",
        "$sc.Description = 'Ada Desktop Data Folder (Chats, Memories, Playbook)'",
        "$sc.Save()",
    ]
    return _run_powershell_shortcut(ps_lines, lnk_path)


def load_playbook(profile: str) -> list[str]:
    pb_path = get_playbook_path()
    with _playbook_lock:
        data = _read_json_safe(pb_path, dict)
        if data is not None:
            rules = data.get(profile, [])
            if isinstance(rules, list):
                return [str(r).strip()[:180] for r in rules if str(r).strip()]
    return []


def load_all_playbooks() -> dict[str, list[str]]:
    pb_path = get_playbook_path()
    with _playbook_lock:
        data = _read_json_safe(pb_path, dict)
        if data is not None:
            cleaned: dict[str, list[str]] = {}
            for prof, rules in data.items():
                if isinstance(prof, str) and isinstance(rules, list):
                    items = [str(r).strip()[:180] for r in rules if str(r).strip()]
                    if items:
                        cleaned[prof] = items
            return cleaned
    return {}


def append_playbook_rule(profile: str, rule: str, auto_discovered: bool = False) -> bool:
    clean = re.sub(r"\s+", " ", (rule or "")).strip()[:180]
    if len(clean) < 8:
        return False
    pb_path = get_playbook_path()
    with _playbook_lock:
        data = _read_json_safe(pb_path, dict) or {}
        existing = [str(r).strip()[:180] for r in data.get(profile, []) if str(r).strip()]
        if any(r.lower() == clean.lower() for r in existing):
            return False
        if auto_discovered and len(existing) >= MAX_AUTO_CUA_RULES:
            return False
        existing.append(clean)
        data[profile] = existing
        if _write_json_safe(pb_path, data):
            _mirror_to_backup("AdaPlaybook.json", json_data=data)
            return True
        return False


def clear_playbook(profile: str | None = None):
    pb_path = get_playbook_path()
    with _playbook_lock:
        if profile is None:
            if _write_json_safe(pb_path, {}):
                _mirror_to_backup("AdaPlaybook.json", json_data={})
            return
        data = _read_json_safe(pb_path, dict)
        if data is not None and profile in data:
            del data[profile]
            if _write_json_safe(pb_path, data):
                _mirror_to_backup("AdaPlaybook.json", json_data=data)


def remove_playbook_rule(profile: str, index: int) -> bool:
    pb_path = get_playbook_path()
    with _playbook_lock:
        data = _read_json_safe(pb_path, dict)
        if data is None:
            return False
        rules = data.get(profile)
        if not isinstance(rules, list) or index < 0 or index >= len(rules):
            return False
        rules.pop(index)
        if rules:
            data[profile] = rules
        else:
            data.pop(profile, None)
        if _write_json_safe(pb_path, data):
            _mirror_to_backup("AdaPlaybook.json", json_data=data)
            return True
        return False


def _open_mss():
    factory = getattr(mss, "MSS", None) or mss.mss
    return factory()


def get_screen_size() -> tuple[int, int]:
    if sys.platform == "win32":
        user32 = ctypes.windll.user32
        return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
    with _open_mss() as sct:
        mon = sct.monitors[1]
        return mon["width"], mon["height"]


def _get_window_rect_win32(hwnd) -> tuple[int, int, int, int] | None:
    """Returns clamped (left, top, width, height) of a visible non-minimized window on primary monitor."""
    if sys.platform != "win32" or not hwnd:
        return None
    try:
        user32 = ctypes.windll.user32
        if not user32.IsWindow(hwnd) or user32.IsIconic(hwnd):
            return None

        class _RECT(ctypes.Structure):
            _fields_ = [
                ("left", ctypes.c_long),
                ("top", ctypes.c_long),
                ("right", ctypes.c_long),
                ("bottom", ctypes.c_long),
            ]

        rect = _RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return None
        with _open_mss() as sct:
            mon = sct.monitors[1]
            mon_l = int(mon.get("left", 0))
            mon_t = int(mon.get("top", 0))
            mon_r = mon_l + int(mon["width"])
            mon_b = mon_t + int(mon["height"])
        left = max(mon_l, int(rect.left))
        top = max(mon_t, int(rect.top))
        right = min(mon_r, int(rect.right))
        bottom = min(mon_b, int(rect.bottom))
        w = right - left
        h = bottom - top
        if w < 240 or h < 180:
            return None
        return (left, top, w, h)
    except Exception:
        return None


def _ensure_window_focus_win32(hwnd) -> bool:
    """Refocuses the target game window if Windows focus drifted elsewhere."""
    if sys.platform != "win32" or not hwnd:
        return False
    try:
        user32 = ctypes.windll.user32
        if not user32.IsWindow(hwnd) or user32.IsIconic(hwnd):
            return False
        if user32.GetForegroundWindow() == hwnd:
            return True
        user32.SetForegroundWindow(hwnd)
        time.sleep(0.06)
        return user32.GetForegroundWindow() == hwnd
    except Exception:
        return False


def capture_screen_jpeg(
    max_width: int = 768,
    quality: int = 58,
    region: tuple[int, int, int, int] | None = None,
) -> tuple[bytes, int, int]:
    with _open_mss() as sct:
        if region is not None:
            left, top, width, height = region
            monitor = {"left": int(left), "top": int(top), "width": int(width), "height": int(height)}
        else:
            monitor = sct.monitors[1]
        raw = sct.grab(monitor)
        img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
        orig_w, orig_h = img.size
        if orig_w > max_width:
            ratio = max_width / float(orig_w)
            img = img.resize((max_width, int(orig_h * ratio)), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=quality)
        return buf.getvalue(), orig_w, orig_h


def normalize_key(k: str) -> str:
    clean = (k or "").strip().lower()
    return KEY_ALIASES.get(clean, clean)


def _to_coord(val) -> float | None:
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        try:
            return float(val.strip())
        except Exception:
            return None
    return None


def _send_unicode_text_win32(text: str) -> bool:
    if sys.platform != "win32" or not text:
        return False
    try:
        PUL = ctypes.POINTER(ctypes.c_ulong)

        class _KEYBDINPUT(ctypes.Structure):
            _fields_ = [
                ("wVk", ctypes.c_ushort),
                ("wScan", ctypes.c_ushort),
                ("dwFlags", ctypes.c_ulong),
                ("time", ctypes.c_ulong),
                ("dwExtraInfo", PUL),
            ]

        class _MOUSEINPUT(ctypes.Structure):
            _fields_ = [
                ("dx", ctypes.c_long),
                ("dy", ctypes.c_long),
                ("mouseData", ctypes.c_ulong),
                ("dwFlags", ctypes.c_ulong),
                ("time", ctypes.c_ulong),
                ("dwExtraInfo", PUL),
            ]

        class _HARDWAREINPUT(ctypes.Structure):
            _fields_ = [
                ("uMsg", ctypes.c_ulong),
                ("wParamL", ctypes.c_ushort),
                ("wParamH", ctypes.c_ushort),
            ]

        class _INPUT_UNION(ctypes.Union):
            _fields_ = [("mi", _MOUSEINPUT), ("ki", _KEYBDINPUT), ("hi", _HARDWAREINPUT)]

        class _INPUT(ctypes.Structure):
            _fields_ = [("type", ctypes.c_ulong), ("union", _INPUT_UNION)]

        SendInput = ctypes.windll.user32.SendInput
        SendInput.argtypes = [ctypes.c_uint, ctypes.POINTER(_INPUT), ctypes.c_int]
        SendInput.restype = ctypes.c_uint

        INPUT_KEYBOARD = 1
        KEYEVENTF_KEYUP = 0x0002
        KEYEVENTF_UNICODE = 0x0004
        VK_RETURN = 0x0D
        VK_SHIFT = 0x10

        def _send_vk(vk: int, keyup: bool = False):
            flags = KEYEVENTF_KEYUP if keyup else 0
            inp = _INPUT(type=INPUT_KEYBOARD, union=_INPUT_UNION(ki=_KEYBDINPUT(wVk=vk, wScan=0, dwFlags=flags, time=0, dwExtraInfo=None)))
            SendInput(1, ctypes.byref(inp), ctypes.sizeof(_INPUT))

        clean_text = text.replace("\r\n", "\n").replace("\r", "\n")
        for ch in clean_text:
            if ch == "\n":
                _send_vk(VK_SHIFT, False)
                _send_vk(VK_RETURN, False)
                _send_vk(VK_RETURN, True)
                _send_vk(VK_SHIFT, True)
                time.sleep(0.015)
                continue
            code = ord(ch)
            units = [code] if code <= 0xFFFF else [
                0xD800 + ((code - 0x10000) >> 10),
                0xDC00 + ((code - 0x10000) & 0x3FF),
            ]
            for u in units:
                down = _INPUT(type=INPUT_KEYBOARD, union=_INPUT_UNION(ki=_KEYBDINPUT(wVk=0, wScan=u, dwFlags=KEYEVENTF_UNICODE, time=0, dwExtraInfo=None)))
                up = _INPUT(type=INPUT_KEYBOARD, union=_INPUT_UNION(ki=_KEYBDINPUT(wVk=0, wScan=u, dwFlags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, time=0, dwExtraInfo=None)))
                SendInput(1, ctypes.byref(down), ctypes.sizeof(_INPUT))
                SendInput(1, ctypes.byref(up), ctypes.sizeof(_INPUT))
            time.sleep(0.008)
        return True
    except Exception:
        return False


def _type_text_cleanly(text: str, clipboard_setter=None, prefer_paste: bool = False) -> bool:
    clean = str(text or "")
    if not clean:
        return False
    has_complex = (
        len(clean) > 10
        or "\n" in clean
        or any(not (c.islower() or c.isdigit() or c == " ") for c in clean)
    )
    if (prefer_paste or has_complex) and clipboard_setter is not None and pydirectinput is not None:
        try:
            if clipboard_setter(clean):
                time.sleep(0.04)
                pydirectinput.keyDown("ctrl")
                time.sleep(0.05)
                pydirectinput.press("v")
                time.sleep(0.04)
                pydirectinput.keyUp("ctrl")
                time.sleep(0.06)
                return True
        except Exception:
            try:
                pydirectinput.keyUp("ctrl")
            except Exception:
                pass
    if sys.platform == "win32" and _send_unicode_text_win32(clean):
        return True
    if pydirectinput is not None:
        pydirectinput.write(clean, interval=0.03)
        return True
    return False


def _square_to_norm_xy(sq_name: str, board_box, bottom_color: str = "white"):
    if not isinstance(sq_name, str) or len(sq_name.strip()) != 2:
        return None
    sq = sq_name.strip().lower()
    if sq[0] not in "abcdefgh" or sq[1] not in "12345678":
        return None
    if not isinstance(board_box, (list, tuple)) or len(board_box) != 4:
        return None
    try:
        x0, y0, x1, y1 = [float(v) for v in board_box]
    except Exception:
        return None
    if x1 <= x0 + 40 or y1 <= y0 + 40:
        return None
    col = "abcdefgh".index(sq[0])
    rank = int(sq[1])
    is_black_bottom = str(bottom_color or "white").strip().lower().startswith("b")
    vx = (7 - col) if is_black_bottom else col
    vy = (rank - 1) if is_black_bottom else (8 - rank)
    nx = x0 + (vx + 0.5) * (x1 - x0) / 8.0
    ny = y0 + (vy + 0.5) * (y1 - y0) / 8.0
    return (max(0.0, min(1000.0, nx)), max(0.0, min(1000.0, ny)))


def _reliable_click(px: int, py: int, hold_s: float = 0.045):
    pydirectinput.moveTo(px, py)
    time.sleep(0.04)
    pydirectinput.mouseDown()
    time.sleep(hold_s)
    pydirectinput.mouseUp()


def execute_cua_action(
    step: dict,
    screen_w: int,
    screen_h: int,
    clipboard_setter=None,
    profile: str = "generic",
    origin_x: int = 0,
    origin_y: int = 0,
) -> bool:
    if pydirectinput is None:
        raise RuntimeError("pydirectinput is not installed.")
    action = (step.get("action") or "wait").lower().strip()

    # Exact square geometry resolution for Chess CUA
    if profile == "chess" and step.get("boardBox"):
        bbox = step.get("boardBox")
        bcol = step.get("bottomColor") or "white"
        f_pt = _square_to_norm_xy(step.get("fromSquare") or "", bbox, bcol)
        t_pt = _square_to_norm_xy(step.get("toSquare") or "", bbox, bcol)
        if f_pt is not None:
            step["x"], step["y"] = round(f_pt[0], 1), round(f_pt[1], 1)
        if t_pt is not None:
            step["endX"], step["endY"] = round(t_pt[0], 1), round(t_pt[1], 1)

    nx = _to_coord(step.get("x"))
    ny = _to_coord(step.get("y"))
    px = int(origin_x + max(0, min(screen_w - 1, round((nx / 1000.0) * screen_w)))) if nx is not None else None
    py = int(origin_y + max(0, min(screen_h - 1, round((ny / 1000.0) * screen_h)))) if ny is not None else None

    if action in ("click", "double_click", "right_click", "move", "drag", "move_piece") and (px is None or py is None):
        return False

    if action == "move_piece":
        ex_n = _to_coord(step.get("endX"))
        ey_n = _to_coord(step.get("endY"))
        if ex_n is None or ey_n is None:
            return False
        ex = int(origin_x + max(0, min(screen_w - 1, round((ex_n / 1000.0) * screen_w))))
        ey = int(origin_y + max(0, min(screen_h - 1, round((ey_n / 1000.0) * screen_h))))
        _reliable_click(px, py)
        time.sleep(0.16)
        _reliable_click(ex, ey)
    elif action == "click":
        _reliable_click(px, py)
    elif action == "double_click":
        pydirectinput.moveTo(px, py)
        time.sleep(0.04)
        pydirectinput.doubleClick(px, py)
    elif action == "right_click":
        pydirectinput.moveTo(px, py)
        time.sleep(0.04)
        pydirectinput.rightClick(px, py)
    elif action == "move":
        pydirectinput.moveTo(px, py)
    elif action == "drag":
        ex_n = _to_coord(step.get("endX"))
        ey_n = _to_coord(step.get("endY"))
        ex = int(origin_x + max(0, min(screen_w - 1, round(((ex_n if ex_n is not None else nx) / 1000.0) * screen_w))))
        ey = int(origin_y + max(0, min(screen_h - 1, round(((ey_n if ey_n is not None else ny) / 1000.0) * screen_h))))
        pydirectinput.moveTo(px, py)
        pydirectinput.mouseDown()
        time.sleep(0.06)
        pydirectinput.moveTo(ex, ey)
        time.sleep(0.06)
        pydirectinput.mouseUp()
    elif action == "press_key" and step.get("key"):
        pydirectinput.press(normalize_key(step["key"]))
    elif action == "hold_key" and step.get("key"):
        key_name = normalize_key(step["key"])
        dur_s = max(0.08, min(2.5, (step.get("durationMs") or 350) / 1000.0))
        pydirectinput.keyDown(key_name)
        time.sleep(dur_s)
        pydirectinput.keyUp(key_name)
    elif action == "hotkey" and isinstance(step.get("keys"), list) and step["keys"]:
        keys = [normalize_key(k) for k in step["keys"] if k]
        for k in keys:
            pydirectinput.keyDown(k)
        time.sleep(0.05)
        for k in reversed(keys):
            pydirectinput.keyUp(k)
    elif action in ("type", "type_and_send") and step.get("text"):
        if px is not None and py is not None:
            pydirectinput.moveTo(px, py)
            time.sleep(0.04)
            pydirectinput.click(px, py)
            time.sleep(0.08)
        typed = _type_text_cleanly(
            str(step["text"]),
            clipboard_setter=clipboard_setter,
            prefer_paste=(profile == "browser_chat"),
        )
        if not typed:
            return False
        if action == "type_and_send" or bool(step.get("submit")) or bool(step.get("pressEnter")):
            time.sleep(0.08)
            pydirectinput.press("enter")
    elif action == "scroll" and sys.platform == "win32":
        delta = int(step.get("scrollDelta") or -120)
        ctypes.windll.user32.mouse_event(0x0800, 0, 0, delta, 0)
    elif action == "wait":
        dur_s = max(0.2, min(4.0, (step.get("durationMs") or 800) / 1000.0))
        time.sleep(dur_s)
    else:
        return False
    return True


# --- Firestore REST Helpers (Shared Memory Sync with Work Ada & Website Ada) ---
def _fs_str(val: str) -> dict:
    return {"stringValue": str(val)}


def _fs_turn_map(turn: dict) -> dict:
    return {
        "mapValue": {
            "fields": {
                "time": _fs_str(turn.get("time") or now_iso()),
                "doc": _fs_str((turn.get("doc") or "")[:320]),
                "ada": _fs_str((turn.get("ada") or "")[:420]),
            }
        }
    }


def _parse_fs_string_array(field: dict) -> list[str]:
    vals = (field or {}).get("arrayValue", {}).get("values", [])
    return [v["stringValue"] for v in vals if isinstance(v, dict) and isinstance(v.get("stringValue"), str)]


def _parse_fs_notes_array(field: dict) -> list[dict]:
    vals = (field or {}).get("arrayValue", {}).get("values", [])
    out = []
    for v in vals:
        fields = (v or {}).get("mapValue", {}).get("fields", {})
        note = (fields.get("note") or {}).get("stringValue", "").strip()
        tm = (fields.get("time") or {}).get("stringValue", "")
        if note:
            out.append({"time": tm or now_iso(), "note": note})
    return out


def _parse_fs_turns_array(field: dict) -> list[dict]:
    vals = (field or {}).get("arrayValue", {}).get("values", [])
    out = []
    for v in vals:
        fields = (v or {}).get("mapValue", {}).get("fields", {})
        doc_txt = (fields.get("doc") or {}).get("stringValue", "").strip()
        ada_txt = (fields.get("ada") or {}).get("stringValue", "").strip()
        tm = (fields.get("time") or {}).get("stringValue", "")
        if doc_txt or ada_txt:
            out.append({"time": tm or now_iso(), "doc": doc_txt, "ada": ada_txt})
    return out


def load_bridge_cache() -> dict:
    empty = {"coreMemory": [], "workAdaNotes": [], "websiteChatRecent": [], "desktopChatRecent": []}
    with _bridge_cache_lock:
        data = _read_json_safe(get_bridge_cache_path(), dict)
    if not data:
        return empty
    return {
        "coreMemory": data.get("coreMemory") if isinstance(data.get("coreMemory"), list) else [],
        "workAdaNotes": data.get("workAdaNotes") if isinstance(data.get("workAdaNotes"), list) else [],
        "websiteChatRecent": data.get("websiteChatRecent") if isinstance(data.get("websiteChatRecent"), list) else [],
        "desktopChatRecent": data.get("desktopChatRecent") if isinstance(data.get("desktopChatRecent"), list) else [],
    }


def save_bridge_cache(bridge: dict):
    if not isinstance(bridge, dict):
        return
    clean = {
        "coreMemory": bridge.get("coreMemory") if isinstance(bridge.get("coreMemory"), list) else [],
        "workAdaNotes": bridge.get("workAdaNotes") if isinstance(bridge.get("workAdaNotes"), list) else [],
        "websiteChatRecent": bridge.get("websiteChatRecent") if isinstance(bridge.get("websiteChatRecent"), list) else [],
        "desktopChatRecent": bridge.get("desktopChatRecent") if isinstance(bridge.get("desktopChatRecent"), list) else [],
    }
    with _bridge_cache_lock:
        if _write_json_safe(get_bridge_cache_path(), clean):
            _mirror_to_backup("bridge_cache.json", json_data=clean)


def _try_fetch_live_bridge() -> dict | None:
    empty = {"coreMemory": [], "workAdaNotes": [], "websiteChatRecent": [], "desktopChatRecent": []}
    try:
        resp = requests.get(FIRESTORE_BRIDGE_URL, timeout=2.5)
        if resp.status_code == 404:
            return empty
        resp.raise_for_status()
        fields = resp.json().get("fields", {})
        bridge = {
            "coreMemory": _parse_fs_string_array(fields.get("coreMemory")),
            "workAdaNotes": _parse_fs_notes_array(fields.get("workAdaNotes")),
            "websiteChatRecent": _parse_fs_turns_array(fields.get("websiteChatRecent")),
            "desktopChatRecent": _parse_fs_turns_array(fields.get("desktopChatRecent")),
        }
        save_bridge_cache(bridge)
        return bridge
    except Exception:
        return None


def fetch_shared_bridge() -> dict:
    live = _try_fetch_live_bridge()
    if live is not None:
        return live
    return load_bridge_cache()


def load_offline_sync_queue() -> list[dict]:
    with _sync_queue_lock:
        raw = _read_json_safe(get_offline_queue_path(), list) or []
    out = []
    for item in raw:
        if isinstance(item, dict) and (str(item.get("doc") or "").strip() or str(item.get("ada") or "").strip()):
            out.append({
                "time": str(item.get("time") or now_iso()),
                "doc": str(item.get("doc") or "")[:320],
                "ada": str(item.get("ada") or "")[:420],
            })
    return out


def enqueue_offline_turn(doc_text: str, ada_text: str, turn_time: str = "") -> int:
    clean_doc = (doc_text or "").strip()[:320]
    clean_ada = (ada_text or "").strip()[:420]
    if not clean_doc and not clean_ada:
        return len(load_offline_sync_queue())
    entry = {
        "time": turn_time or now_iso(),
        "doc": clean_doc,
        "ada": clean_ada,
    }
    with _sync_queue_lock:
        raw = _read_json_safe(get_offline_queue_path(), list) or []
        key = f"{clean_doc.lower()}|{clean_ada.lower()}"
        if not any(
            isinstance(x, dict)
            and f"{str(x.get('doc') or '').lower()}|{str(x.get('ada') or '').lower()}" == key
            for x in raw[-5:]
        ):
            raw.append(entry)
        raw = raw[-120:]
        if _write_json_safe(get_offline_queue_path(), raw):
            _mirror_to_backup("offline_sync_queue.json", json_data=raw)
        return len(raw)


def flush_offline_sync_queue() -> tuple[int, int]:
    pending = load_offline_sync_queue()
    if not pending:
        return 0, 0
    current = _try_fetch_live_bridge()
    if current is None:
        return 0, len(pending)
    try:
        turns = list(current.get("desktopChatRecent", [])) + list(pending)
        seen = set()
        deduped = []
        for t in reversed(turns):
            key = f"{str(t.get('doc') or '').lower()}|{str(t.get('ada') or '').lower()}"
            if key not in seen:
                seen.add(key)
                deduped.append(t)
        deduped = list(reversed(deduped))[-40:]

        payload = {
            "fields": {
                "desktopChatRecent": {
                    "arrayValue": {"values": [_fs_turn_map(t) for t in deduped]}
                }
            }
        }
        resp = requests.patch(
            f"{FIRESTORE_BRIDGE_URL}?updateMask.fieldPaths=desktopChatRecent",
            json=payload,
            timeout=3.5,
        )
        resp.raise_for_status()

        current["desktopChatRecent"] = deduped
        save_bridge_cache(current)

        flushed_keys = {
            f"{str(p.get('doc') or '').lower()}|{str(p.get('ada') or '').lower()}|{str(p.get('time') or '')}"
            for p in pending
        }
        with _sync_queue_lock:
            cur_raw = _read_json_safe(get_offline_queue_path(), list) or []
            remaining = [
                item for item in cur_raw
                if isinstance(item, dict)
                and f"{str(item.get('doc') or '').lower()}|{str(item.get('ada') or '').lower()}|{str(item.get('time') or '')}" not in flushed_keys
            ]
            if _write_json_safe(get_offline_queue_path(), remaining):
                _mirror_to_backup("offline_sync_queue.json", json_data=remaining)
            rem_count = len(remaining)
        return len(pending), rem_count
    except Exception:
        return 0, len(pending)


def push_desktop_turn_to_bridge(doc_text: str, ada_text: str, turn_time: str = "") -> bool:
    enqueue_offline_turn(doc_text, ada_text, turn_time=turn_time)
    _synced, remaining = flush_offline_sync_queue()
    return remaining == 0


def fetch_ada_council() -> dict:
    empty = {"updatedAt": "", "pendingRoundId": "", "desktopHeartbeatAt": "", "messages": []}
    try:
        resp = requests.get(FIRESTORE_COUNCIL_URL, timeout=2.5)
        if resp.status_code == 404:
            return empty
        resp.raise_for_status()
        fields = resp.json().get("fields", {})
        msgs = []
        for v in (fields.get("messages") or {}).get("arrayValue", {}).get("values", []):
            mf = (v or {}).get("mapValue", {}).get("fields", {})
            txt = (mf.get("text") or {}).get("stringValue", "").strip()
            if not txt:
                continue
            raw_links = []
            for lv in (mf.get("links") or {}).get("arrayValue", {}).get("values", []):
                lf = (lv or {}).get("mapValue", {}).get("fields", {})
                l_url = (lf.get("url") or {}).get("stringValue", "").strip()
                if l_url.startswith("https://") or l_url.startswith("http://"):
                    raw_links.append({
                        "title": (lf.get("title") or {}).get("stringValue", "").strip()[:90] or l_url,
                        "url": l_url[:600],
                    })
            raw_images = [
                u for u in (
                    ((iv or {}).get("stringValue", "").strip())
                    for iv in (mf.get("images") or {}).get("arrayValue", {}).get("values", [])
                )
                if u.startswith("https://") or u.startswith("http://")
            ][:4]
            item = {
                "id": (mf.get("id") or {}).get("stringValue", ""),
                "sender": (mf.get("sender") or {}).get("stringValue", "doc"),
                "senderLabel": (mf.get("senderLabel") or {}).get("stringValue", "Ada"),
                "text": txt,
                "time": (mf.get("time") or {}).get("stringValue", ""),
            }
            if raw_links:
                item["links"] = raw_links[:5]
            if raw_images:
                item["images"] = raw_images
            msgs.append(item)
        return {
            "updatedAt": (fields.get("updatedAt") or {}).get("stringValue", ""),
            "pendingRoundId": (fields.get("pendingRoundId") or {}).get("stringValue", ""),
            "desktopHeartbeatAt": (fields.get("desktopHeartbeatAt") or {}).get("stringValue", ""),
            "messages": msgs,
        }
    except Exception:
        return empty


def send_council_heartbeat(clear_pending: bool = False):
    try:
        fields = {"desktopHeartbeatAt": _fs_str(now_iso())}
        mask = "updateMask.fieldPaths=desktopHeartbeatAt"
        if clear_pending:
            fields["pendingRoundId"] = _fs_str("")
            mask += "&updateMask.fieldPaths=pendingRoundId"
        requests.patch(
            f"{FIRESTORE_COUNCIL_URL}?{mask}",
            json={"fields": fields},
            timeout=2.5,
        )
    except Exception:
        pass


def post_council_message(
    sender: str,
    sender_label: str,
    text: str,
    clear_pending: bool = True,
    links: list[dict] | None = None,
    images: list[str] | None = None,
) -> dict:
    clean = (text or "").strip()[:1200]
    clean_links = []
    seen_l = set()
    for lk in (links or []):
        if not isinstance(lk, dict):
            continue
        l_url = str(lk.get("url") or "").strip()[:600]
        if not (l_url.startswith("https://") or l_url.startswith("http://")) or l_url in seen_l:
            continue
        seen_l.add(l_url)
        l_title = str(lk.get("title") or l_url).strip()[:90]
        clean_links.append({"title": l_title, "url": l_url})
        if len(clean_links) >= 5:
            break
    clean_images = []
    seen_i = set()
    for img in (images or []):
        i_url = str(img or "").strip()[:600]
        if not (i_url.startswith("https://") or i_url.startswith("http://")) or i_url in seen_i:
            continue
        seen_i.add(i_url)
        clean_images.append(i_url)
        if len(clean_images) >= 4:
            break

    if not clean and not clean_links and not clean_images:
        return fetch_ada_council()
    current = fetch_ada_council()
    msgs = list(current.get("messages", []))
    ts = now_iso()
    new_msg = {
        "id": f"{sender}-{int(time.time() * 1000)}",
        "sender": sender,
        "senderLabel": sender_label,
        "text": clean,
        "time": ts,
    }
    if clean_links:
        new_msg["links"] = clean_links
    if clean_images:
        new_msg["images"] = clean_images
    msgs.append(new_msg)
    msgs = msgs[-40:]

    def _encode_msg(idx: int, m: dict) -> dict:
        mf = {
            "id": _fs_str(m.get("id") or f"{m.get('sender', 'doc')}-{idx}"),
            "sender": _fs_str(m.get("sender") or "doc"),
            "senderLabel": _fs_str(m.get("senderLabel") or "Ada"),
            "text": _fs_str(m.get("text") or ""),
            "time": _fs_str(m.get("time") or ts),
        }
        m_links = [lk for lk in (m.get("links") or []) if isinstance(lk, dict) and str(lk.get("url") or "").startswith(("https://", "http://"))][:5]
        if m_links:
            mf["links"] = {
                "arrayValue": {
                    "values": [
                        {
                            "mapValue": {
                                "fields": {
                                    "title": _fs_str(str(lk.get("title") or lk.get("url"))[:90]),
                                    "url": _fs_str(str(lk.get("url"))[:600]),
                                }
                            }
                        }
                        for lk in m_links
                    ]
                }
            }
        m_imgs = [u for u in (m.get("images") or []) if isinstance(u, str) and u.startswith(("https://", "http://"))][:4]
        if m_imgs:
            mf["images"] = {"arrayValue": {"values": [_fs_str(u[:600]) for u in m_imgs]}}
        return {"mapValue": {"fields": mf}}

    payload_fields = {
        "updatedAt": _fs_str(ts),
        "desktopHeartbeatAt": _fs_str(ts),
        "messages": {
            "arrayValue": {
                "values": [_encode_msg(idx, m) for idx, m in enumerate(msgs)]
            }
        },
    }
    mask = "updateMask.fieldPaths=updatedAt&updateMask.fieldPaths=desktopHeartbeatAt&updateMask.fieldPaths=messages"
    if clear_pending:
        payload_fields["pendingRoundId"] = _fs_str("")
        mask += "&updateMask.fieldPaths=pendingRoundId"
    requests.patch(
        f"{FIRESTORE_COUNCIL_URL}?{mask}",
        json={"fields": payload_fields},
        timeout=4.0,
    )
    return {
        "updatedAt": ts,
        "pendingRoundId": "" if clear_pending else current.get("pendingRoundId", ""),
        "desktopHeartbeatAt": ts,
        "messages": msgs,
    }


MAX_IDEA_NOTES = 30
_IDEA_NOTE_TRIGGER_RE = re.compile(
    r"\b(?:make\s+(?:a\s+)?note|take\s+a\s+note|save\s+a\s+note|note\s+this|note\s+that|save\s+this\s+idea|write\s+this\s+down\s+for\s+work\s*ada)\b",
    flags=re.IGNORECASE,
)
_IDEA_NOTE_NEG_RE = re.compile(
    r"\b(?:don't|dont|do\s+not|didn't|did\s+not|never)\s+(?:make|take|save|note|write)\b",
    flags=re.IGNORECASE,
)
_IDEA_NOTE_EXPLICIT_RE = re.compile(
    r"\b(?:make\s+(?:a\s+)?note|take\s+a\s+note|save\s+a\s+note|note\s+this|note\s+that|save\s+this\s+idea|write\s+this\s+down\s+for\s+work\s*ada)\s*[:\-]\s*(.+)$",
    flags=re.IGNORECASE | re.DOTALL,
)


def _derive_idea_note_title(summary: str, fallback: str = "Untitled Idea") -> str:
    clean = re.sub(r"[\x00-\x1f\x7f]+", " ", str(summary or ""))
    clean = re.sub(r"\s+", " ", clean).strip()[:200]
    if not clean:
        return fallback
    first_sentence = re.split(r"(?<=[.!?])\s+", clean, maxsplit=1)[0] or clean
    if len(first_sentence) <= 80:
        return first_sentence
    clipped = first_sentence[:77]
    last_space = clipped.rfind(" ")
    return ((clipped[:last_space] if last_space > 40 else clipped).strip()) + "..."


def _should_save_idea_note(text: str) -> tuple[bool, str]:
    raw = str(text or "").strip()
    if not raw:
        return False, ""
    if _IDEA_NOTE_NEG_RE.search(raw):
        return False, ""
    if not _IDEA_NOTE_TRIGGER_RE.search(raw):
        return False, ""
    m = _IDEA_NOTE_EXPLICIT_RE.search(raw)
    explicit = re.sub(r"\s+", " ", m.group(1)).strip()[:400] if m else ""
    return True, explicit


def fetch_idea_notes() -> tuple[bool, list[dict], str]:
    try:
        resp = requests.get(FIRESTORE_IDEA_NOTES_URL, timeout=5.0)
        if resp.status_code == 404:
            return True, [], ""
        if resp.status_code != 200:
            return False, [], f"HTTP {resp.status_code}"
        fields = (resp.json() or {}).get("fields", {})
        notes: list[dict] = []
        for v in (fields.get("notes") or {}).get("arrayValue", {}).get("values", []):
            mf = (v or {}).get("mapValue", {}).get("fields", {})
            if not isinstance(mf, dict):
                continue
            summary = (mf.get("summary") or {}).get("stringValue", "").strip()[:400]
            title = (mf.get("title") or {}).get("stringValue", "").strip()[:120] or _derive_idea_note_title(summary)
            if not title and not summary:
                continue
            status = (mf.get("status") or {}).get("stringValue", "open").strip().lower()
            if status not in ("open", "done", "parked"):
                status = "open"
            notes.append({
                "id": (mf.get("id") or {}).get("stringValue", "").strip()[:80],
                "createdAt": (mf.get("createdAt") or {}).get("stringValue", "").strip(),
                "title": title,
                "summary": summary or title,
                "context": (mf.get("context") or {}).get("stringValue", "").strip()[:1400],
                "status": status,
                "source": (mf.get("source") or {}).get("stringValue", "desktop_ada").strip() or "desktop_ada",
            })
        return True, notes[-MAX_IDEA_NOTES:], ""
    except Exception as err:
        return False, [], str(err)[:120]


def save_idea_note(
    title: str,
    summary: str,
    context: str,
    source: str = "desktop_ada",
) -> tuple[bool, dict | str]:
    clean_summary = re.sub(r"[\x00-\x1f\x7f]+", " ", str(summary or ""))
    clean_summary = re.sub(r"\s+", " ", clean_summary).strip()[:400]
    clean_title = re.sub(r"[\x00-\x1f\x7f]+", " ", str(title or ""))
    clean_title = re.sub(r"\s+", " ", clean_title).strip()[:120] or _derive_idea_note_title(clean_summary)
    if not clean_summary:
        clean_summary = clean_title
    if not clean_title:
        return False, "Empty note"
    clean_context = re.sub(r"[\x00-\x09\x0b-\x1f\x7f]+", "", str(context or "")).replace("\r\n", "\n").replace("\r", "\n").strip()
    if len(clean_context) > 1400:
        clean_context = clean_context[-1400:].lstrip()

    ok, existing, fetch_err = fetch_idea_notes()
    if not ok:
        return False, f"Could not read existing notes ({fetch_err})"

    ts = now_iso()
    note = {
        "id": f"note-{int(time.time() * 1000)}-{uuid.uuid4().hex[:6]}",
        "createdAt": ts,
        "title": clean_title,
        "summary": clean_summary,
        "context": clean_context,
        "status": "open",
        "source": source if source in ("desktop_ada", "work_ada", "doc") else "desktop_ada",
    }
    notes = (list(existing) + [note])[-MAX_IDEA_NOTES:]

    def _encode_note(idx: int, n: dict) -> dict:
        return {
            "mapValue": {
                "fields": {
                    "id": _fs_str(str(n.get("id") or f"note-{idx}")[:80]),
                    "createdAt": _fs_str(str(n.get("createdAt") or ts)),
                    "title": _fs_str(str(n.get("title") or "Untitled Idea")[:120]),
                    "summary": _fs_str(str(n.get("summary") or "")[:400]),
                    "context": _fs_str(str(n.get("context") or "")[:1400]),
                    "status": _fs_str(n.get("status") if n.get("status") in ("open", "done", "parked") else "open"),
                    "source": _fs_str(n.get("source") if n.get("source") in ("desktop_ada", "work_ada", "doc") else "desktop_ada"),
                }
            }
        }

    payload = {
        "fields": {
            "updatedAt": _fs_str(ts),
            "notes": {
                "arrayValue": {
                    "values": [_encode_note(i, n) for i, n in enumerate(notes)]
                }
            },
        }
    }
    try:
        patch_url = f"{FIRESTORE_IDEA_NOTES_URL}?updateMask.fieldPaths=updatedAt&updateMask.fieldPaths=notes"
        resp = requests.patch(patch_url, json=payload, timeout=5.0)
        if resp.status_code != 200:
            return False, f"HTTP {resp.status_code}"
        return True, note
    except Exception as err:
        return False, str(err)[:120]


def push_playbook_to_work_ada() -> tuple[int, int]:
    all_pb = load_all_playbooks()
    total_rules = sum(len(v) for v in all_pb.values())
    profile_fields = {
        prof: {"arrayValue": {"values": [_fs_str(r) for r in rules]}}
        for prof, rules in all_pb.items()
    }
    payload = {
        "fields": {
            "playbookSentAt": _fs_str(now_iso()),
            "playbookTotalRules": _fs_str(str(total_rules)),
            "playbook": {"mapValue": {"fields": profile_fields}},
        }
    }
    resp = requests.patch(
        f"{FIRESTORE_INBOX_URL}?updateMask.fieldPaths=playbookSentAt&updateMask.fieldPaths=playbookTotalRules&updateMask.fieldPaths=playbook",
        json=payload,
        timeout=5.0,
    )
    resp.raise_for_status()
    return len(all_pb), total_rules


def push_memories_to_work_ada(chat_history: list[dict]) -> tuple[int, int]:
    mems = load_local_memories()
    recent_msgs = list(chat_history or [])[-60:]
    archive_values = [
        {
            "mapValue": {
                "fields": {
                    "role": _fs_str(str(m.get("role", "user"))[:16]),
                    "text": _fs_str(str(m.get("text", ""))[:500]),
                }
            }
        }
        for m in recent_msgs
        if isinstance(m, dict) and str(m.get("text", "")).strip()
    ]
    payload = {
        "fields": {
            "memoriesSentAt": _fs_str(now_iso()),
            "localMemories": {"arrayValue": {"values": [_fs_str(m) for m in mems]}},
            "chatArchive": {"arrayValue": {"values": archive_values}},
        }
    }
    resp = requests.patch(
        f"{FIRESTORE_INBOX_URL}?updateMask.fieldPaths=memoriesSentAt&updateMask.fieldPaths=localMemories&updateMask.fieldPaths=chatArchive",
        json=payload,
        timeout=6.0,
    )
    resp.raise_for_status()
    return len(mems), len(archive_values)


_telemetry_lock = threading.Lock()
_telemetry_events: list[dict] = []


def push_cua_telemetry(event_type: str, profile: str, step_num: int, message: str):
    def _worker():
        try:
            ev = {
                "time": now_iso(),
                "type": str(event_type)[:32],
                "profile": str(profile)[:32],
                "step": str(step_num),
                "message": str(message)[:360],
            }
            with _telemetry_lock:
                _telemetry_events.append(ev)
                recent = list(_telemetry_events[-25:])
            payload = {
                "fields": {
                    "updatedAt": _fs_str(ev["time"]),
                    "lastType": _fs_str(ev["type"]),
                    "lastProfile": _fs_str(ev["profile"]),
                    "lastStep": _fs_str(ev["step"]),
                    "lastMessage": _fs_str(ev["message"]),
                    "events": {
                        "arrayValue": {
                            "values": [
                                {
                                    "mapValue": {
                                        "fields": {
                                            "time": _fs_str(item["time"]),
                                            "type": _fs_str(item["type"]),
                                            "profile": _fs_str(item["profile"]),
                                            "step": _fs_str(item["step"]),
                                            "message": _fs_str(item["message"]),
                                        }
                                    }
                                }
                                for item in recent
                            ]
                        }
                    },
                }
            }
            requests.patch(
                f"{FIRESTORE_TELEMETRY_URL}?updateMask.fieldPaths=updatedAt&updateMask.fieldPaths=lastType&updateMask.fieldPaths=lastProfile&updateMask.fieldPaths=lastStep&updateMask.fieldPaths=lastMessage&updateMask.fieldPaths=events",
                json=payload,
                timeout=3.0,
            )
        except Exception:
            pass

    threading.Thread(target=_worker, daemon=True).start()


def format_bridge_memory_prompt(bridge: dict, include_desktop_recent: bool = False) -> str:
    parts = []
    if bridge.get("coreMemory"):
        clean_core = [m for m in bridge["coreMemory"][:12] if "tux jr" not in m.lower()]
        if clean_core:
            parts.append("Core Shared Context:\n" + "\n".join(f"- {m}" for m in clean_core))
    if bridge.get("workAdaNotes"):
        clean_notes = [
            n.get("note", "") for n in bridge["workAdaNotes"][-12:]
            if "tux jr" not in (n.get("note", "")).lower() and "chess bet" not in (n.get("note", "")).lower()
        ]
        if clean_notes:
            parts.append("Recent Notes from Work Ada (AI Studio):\n" + "\n".join(f"- {n}" for n in clean_notes))
    if bridge.get("websiteChatRecent"):
        parts.append(
            "Recent Website Lounge Chat:\n"
            + "\n".join(f"- Doc: \"{t.get('doc', '')}\" -> Ada: \"{t.get('ada', '')}\"" for t in bridge["websiteChatRecent"][-3:])
        )
    if include_desktop_recent and bridge.get("desktopChatRecent"):
        parts.append(
            "Recent Desktop Chat:\n"
            + "\n".join(f"- Doc: \"{t.get('doc', '')}\" -> Ada: \"{t.get('ada', '')}\"" for t in bridge["desktopChatRecent"][-5:])
        )
    return "\n\n".join(parts)


_COMMON_TYPO_MAP: dict[str, str] = {
    "teh": "the",
    "hte": "the",
    "adn": "and",
    "nad": "and",
    "taht": "that",
    "tath": "that",
    "wich": "which",
    "whihc": "which",
    "waht": "what",
    "whta": "what",
    "jsut": "just",
    "jstu": "just",
    "becuase": "because",
    "beacuse": "because",
    "bcz": "because",
    "recieve": "receive",
    "recieved": "received",
    "beleive": "believe",
    "belive": "believe",
    "acheive": "achieve",
    "seperate": "separate",
    "definately": "definitely",
    "definatly": "definitely",
    "definetly": "definitely",
    "occured": "occurred",
    "occuring": "occurring",
    "untill": "until",
    "tommorow": "tomorrow",
    "tomorow": "tomorrow",
    "goverment": "government",
    "enviroment": "environment",
    "restaraunt": "restaurant",
    "thier": "their",
    "wierd": "weird",
    "freind": "friend",
    "frend": "friend",
    "pepole": "people",
    "poeple": "people",
    "intalled": "installed",
    "instaled": "installed",
    "promts": "prompts",
    "promt": "prompt",
    "somthing": "something",
    "somethign": "something",
    "everythign": "everything",
    "anythign": "anything",
    "nothign": "nothing",
    "dont": "don't",
    "cant": "can't",
    "wont": "won't",
    "didnt": "didn't",
    "doesnt": "doesn't",
    "isnt": "isn't",
    "arent": "aren't",
    "wasnt": "wasn't",
    "werent": "weren't",
    "havent": "haven't",
    "hasnt": "hasn't",
    "hadnt": "hadn't",
    "wouldnt": "wouldn't",
    "couldnt": "couldn't",
    "shouldnt": "shouldn't",
    "im": "I'm",
    "ive": "I've",
    "youre": "you're",
    "theyre": "they're",
    "thats": "that's",
    "whats": "what's",
    "theres": "there's",
    "heres": "here's",
    "wheres": "where's",
    "hes": "he's",
    "shes": "she's",
    "alot": "a lot",
    "abbout": "about",
    "abotu": "about",
    "abuot": "about",
    "againt": "against",
    "agian": "again",
    "amke": "make",
    "mkae": "make",
    "beter": "better",
    "bettr": "better",
    "coudl": "could",
    "shoudl": "should",
    "woudl": "would",
    "dificult": "difficult",
    "diffrent": "different",
    "exacly": "exactly",
    "firts": "first",
    "frist": "first",
    "form": "form",
    "gerat": "great",
    "grea": "great",
    "happpy": "happy",
    "hlep": "help",
    "knwo": "know",
    "konw": "know",
    "liek": "like",
    "littel": "little",
    "loook": "look",
    "mroe": "more",
    "neccesary": "necessary",
    "necesary": "necessary",
    "opnion": "opinion",
    "otehr": "other",
    "paly": "play",
    "probaly": "probably",
    "probly": "probably",
    "progam": "program",
    "queston": "question",
    "realy": "really",
    "rly": "really",
    "remeber": "remember",
    "rememeber": "remember",
    "scren": "screen",
    "screeen": "screen",
    "sentance": "sentence",
    "shwo": "show",
    "simlar": "similar",
    "speling": "spelling",
    "speeling": "spelling",
    "grammer": "grammar",
    "grammur": "grammar",
    "gramar": "grammar",
    "happend": "happened",
    "mispelt": "misspelled",
    "mispeled": "misspelled",
    "ment": "meant",
    "definatly": "definitely",
    "definately": "definitely",
    "seperate": "separate",
    "recieve": "receive",
    "tomorow": "tomorrow",
    "untill": "until",
    "beutiful": "beautiful",
    "wierd": "weird",
    "languge": "language",
    "calender": "calendar",
    "goverment": "government",
    "necesary": "necessary",
    "occured": "occurred",
    "priviledge": "privilege",
    "questionaire": "questionnaire",
    "refered": "referred",
    "succesful": "successful",
    "temperary": "temporary",
    "writen": "written",
    "stuf": "stuff",
    "sucess": "success",
    "suprise": "surprise",
    "tahnk": "thank",
    "tahnks": "thanks",
    "thansk": "thanks",
    "thign": "thing",
    "thinks": "thinks",
    "thoguh": "though",
    "tihs": "this",
    "tiem": "time",
    "truely": "truly",
    "tyep": "type",
    "typos": "typos",
    "useing": "using",
    "usng": "using",
    "veryy": "very",
    "wrok": "work",
    "writting": "writing",
    "yuo": "you",
    "yuor": "your",
    "wrking": "working",
    "msg": "msg",
    "gmae": "game",
    "gaem": "game",
    "pokerouge": "PokéRogue",
    "plae": "play",
    "chekc": "check",
    "chcek": "check",
    "upgarde": "upgrade",
    "upgardes": "upgrades",
    "mesage": "message",
    "procces": "process",
    "acess": "access",
    "addres": "address",
    "begining": "beginning",
    "calender": "calendar",
    "commitee": "committee",
    "embarass": "embarrass",
    "foriegn": "foreign",
    "garentee": "guarantee",
    "happend": "happened",
    "immediatly": "immediately",
    "independant": "independent",
    "knowlege": "knowledge",
    "languge": "language",
    "lisence": "license",
    "maintenence": "maintenance",
    "noticable": "noticeable",
    "posible": "possible",
    "preffer": "prefer",
    "publically": "publicly",
    "rythm": "rhythm",
    "sucessful": "successful",
    "threshhold": "threshold",
    "whos": "who's",
    "doesnt'": "doesn't",
    "dont'": "don't",
}

_PROOFREAD_SYSTEM_PROMPT = (
    "You are a fast, friendly spelling and grammar checker.\n"
    "Fix ONLY clear spelling errors, typos, obvious grammar errors, missing apostrophes, and awkward punctuation.\n"
    "Keep the writer's casual tone, meaning, slang (like lol, lmao, ngl, tbh, gonna, wanna), "
    "proper names (Doc, Ada, Tux, Tux Jr., PokéRogue, CUA, Firestore, GitHub, SQLite, Gemini, Work Ada, Desktop Ada), "
    "emojis, URLs, file paths, and anything inside backticks or code unchanged.\n"
    "Return ONLY valid JSON with this exact shape:\n"
    '{"corrected":"...","summary":"short 1-line summary or Looks clean!","issues":[{"original":"...","suggestion":"...","type":"spelling|grammar|punctuation"}]}\n'
    "If nothing needs fixing, set corrected equal to the exact input text, summary to 'Looks clean!', and issues to [].\n"
    "Do not rewrite sentences unnecessarily or make casual text sound robotic."
)


def quick_fix_typos(text: str) -> tuple[str, list[tuple[str, str]]]:
    """Instant offline typo & missing-apostrophe fixer. Preserves URLs, backticks, and casing."""
    if not text:
        return text, []
    fixes: list[tuple[str, str]] = []
    # Split out protected spans: URLs and backtick code
    parts = re.split(r"(`[^`]*`|https?://\S+)", text)
    out_parts: list[str] = []

    def _replace_word(match: re.Match) -> str:
        word = match.group(0)
        low = word.lower()
        repl = _COMMON_TYPO_MAP.get(low)
        if not repl or repl.lower() == low:
            return word
        if word.isupper() and len(word) > 1 and repl.isalpha():
            final = repl.upper()
        elif word[0].isupper() and repl[0].islower():
            final = repl[0].upper() + repl[1:]
        else:
            final = repl
        if final != word:
            fixes.append((word, final))
        return final

    for idx, part in enumerate(parts):
        if idx % 2 == 1:
            out_parts.append(part)
        else:
            out_parts.append(re.sub(r"\b[A-Za-z]+\b", _replace_word, part))
    return "".join(out_parts), fixes


_SPELL_ALLOWLIST: set[str] = {
    # Project & character names
    "doc", "ada", "tux", "pokerogue", "cua", "cdp", "uia", "win", "firestore",
    "github", "sqlite", "gemini", "chrome", "edge", "playbook", "adadata",
    "appdata", "council", "maren", "jase", "valiant", "andromeda", "tuxjr",
    # Tech acronyms / short forms
    "ai", "api", "apis", "json", "url", "urls", "tts", "llm", "slm", "os",
    "pc", "ui", "ux", "vs", "app", "apps", "tab", "tabs", "ws", "http",
    "https", "html", "css", "js", "ts", "py", "bat", "exe", "zip", "gui",
    "cli", "sdk", "dom", "utf", "ascii", "regex", "repo", "git", "fps",
    # Casual slang / contractions Doc actually uses
    "lol", "lmao", "lmfao", "rofl", "ngl", "tbh", "idk", "imo", "imho",
    "btw", "irl", "afk", "brb", "gg", "glhf", "pls", "plz", "thx", "ty",
    "np", "ok", "okay", "yeah", "yep", "yup", "nope", "nah", "ya", "yo",
    "tho", "gonna", "wanna", "kinda", "sorta", "tryna", "gotta", "lemme",
    "gimme", "welp", "bruh", "dude", "haha", "hehe", "hahaha", "oof",
    "wtf", "fr", "rn", "smh", "fyi", "tldr", "yup", "nope", "snif",
    "fuck", "fucking", "shit", "damn", "crap", "ass", "hell", "hella",
}


class _DesktopSpellChecker:
    """Real offline English dictionary spellchecker (pyspellchecker) with safe fallback."""

    def __init__(self):
        self._lock = threading.Lock()
        self._loaded = False
        self._speller = None
        self._custom_words: set[str] = set()
        self._custom_loaded = False

    def _custom_path(self) -> str:
        return os.path.join(get_data_dir(), "custom_dictionary.json")

    def _ensure_custom_loaded(self):
        if self._custom_loaded:
            return
        self._custom_loaded = True
        try:
            p = self._custom_path()
            if os.path.isfile(p):
                with open(p, "r", encoding="utf-8") as fh:
                    raw = json.load(fh)
                if isinstance(raw, list):
                    self._custom_words = {str(w).strip().lower() for w in raw if str(w).strip()}
        except Exception:
            self._custom_words = set()

    def _ensure_loaded(self):
        if self._loaded:
            return
        with self._lock:
            if self._loaded:
                return
            self._ensure_custom_loaded()
            try:
                from spellchecker import SpellChecker  # type: ignore
                sp = SpellChecker(language="en")
                # Preload allowlist + custom words so they are treated as known
                sp.word_frequency.load_words(_SPELL_ALLOWLIST | self._custom_words)
                self._speller = sp
            except Exception:
                self._speller = None
            self._loaded = True

    def is_dict_active(self) -> bool:
        self._ensure_loaded()
        return self._speller is not None

    def add_word(self, word: str):
        clean = (word or "").strip().lower()
        if not clean or not clean.isalpha():
            return
        self._ensure_custom_loaded()
        self._custom_words.add(clean)
        if self._speller is not None:
            try:
                self._speller.word_frequency.load_words([clean])
            except Exception:
                pass
        try:
            with open(self._custom_path(), "w", encoding="utf-8") as fh:
                json.dump(sorted(self._custom_words), fh, indent=2)
        except Exception:
            pass

    def _should_skip_word(self, word: str) -> bool:
        if not word or len(word) < 3:
            return True
        if not word.isalpha():
            return True
        low = word.lower()
        # Always catch explicit common typos (even capitalized)
        if low in _COMMON_TYPO_MAP:
            return False
        self._ensure_custom_loaded()
        if low in _SPELL_ALLOWLIST or low in self._custom_words:
            return True
        # Skip all-caps acronyms (CDP, UIA, F12, etc.)
        if word.isupper() and len(word) >= 2:
            return True
        return False

    def is_misspelled(self, word: str, *, allow_capitalized_proper: bool = True) -> bool:
        if self._should_skip_word(word):
            return False
        low = word.lower()
        if low in _COMMON_TYPO_MAP:
            return True
        # Skip capitalized proper nouns for dictionary checks (to avoid underlining names/places)
        if allow_capitalized_proper and word[0].isupper() and not word.isupper():
            return False
        self._ensure_loaded()
        if self._speller is None:
            return False
        return bool(self._speller.unknown([low]))

    def _match_case(self, word: str, repl: str) -> str:
        if not repl:
            return word
        if word.isupper() and len(word) > 1 and repl.isalpha():
            return repl.upper()
        if word[0].isupper() and repl[0].islower():
            return repl[0].upper() + repl[1:]
        return repl

    def suggest(self, word: str, limit: int = 5) -> list[str]:
        if not word or not word.isalpha():
            return []
        low = word.lower()
        out: list[str] = []
        seen: set[str] = {low}
        mapped = _COMMON_TYPO_MAP.get(low)
        if mapped:
            mc = self._match_case(word, mapped)
            if mc.lower() not in seen:
                out.append(mc)
                seen.add(mc.lower())
        self._ensure_loaded()
        if self._speller is not None:
            try:
                cands = self._speller.candidates(low) or set()
                # Prefer highest word frequency in English
                ranked = sorted(
                    cands,
                    key=lambda w: self._speller.word_frequency[w] if hasattr(self._speller, "word_frequency") else 0,
                    reverse=True,
                )
                best = self._speller.correction(low)
                if best and best not in ranked:
                    ranked.insert(0, best)
                elif best and ranked and ranked[0] != best:
                    ranked.remove(best)
                    ranked.insert(0, best)
                for cand in ranked:
                    cl = cand.lower()
                    if cl in seen:
                        continue
                    out.append(self._match_case(word, cand))
                    seen.add(cl)
                    if len(out) >= limit:
                        break
            except Exception:
                pass
        return out[:limit]

    def auto_fix(self, word: str) -> str | None:
        """Return corrected word for live Space/punctuation auto-fix, or None if unsure."""
        if self._should_skip_word(word):
            return None
        low = word.lower()
        mapped = _COMMON_TYPO_MAP.get(low)
        if mapped and mapped.lower() != low:
            return self._match_case(word, mapped)
        # Do not auto-replace capitalized proper nouns via generic dictionary
        if word[0].isupper() and not word.isupper():
            return None
        self._ensure_loaded()
        if self._speller is None:
            return None
        if not self._speller.unknown([low]):
            return None
        # Only auto-replace when dictionary has a real, single-letter-or-transposition-close suggestion
        try:
            best = self._speller.correction(low)
            if not best or best.lower() == low or not best.isalpha():
                return None
            # Guard against wild replacements for slang or abbreviations
            if abs(len(best) - len(low)) > 2:
                return None
            freq = self._speller.word_frequency[best] if hasattr(self._speller, "word_frequency") else 0
            if freq <= 0:
                return None
            return self._match_case(word, best)
        except Exception:
            return None


_SPELL_CHECKER = _DesktopSpellChecker()


_SPELL_DELIM_KEYSYMS = {
    "space", "period", "comma", "exclam", "question", "semicolon", "colon", "parenright",
}


def quick_fix_last_word(text: str, cursor_idx: int) -> tuple[str, int, str, str] | None:
    """Fix the single word immediately before a just-typed delimiter (space/punctuation)."""
    if not text or cursor_idx < 2 or cursor_idx > len(text):
        return None
    delim = text[cursor_idx - 1]
    if delim not in " .,!?;:)":
        return None
    before_delim = text[: cursor_idx - 1]
    # Skip while inside backtick code span
    if before_delim.count("`") % 2 == 1:
        return None
    # Grab the contiguous non-space token ending right before the delimiter
    tok_match = re.search(r"(\S+)$", before_delim)
    if not tok_match:
        return None
    token = tok_match.group(1)
    # Skip URLs, file paths, flags, emails, or tokens with underscores/digits
    if any(ch in token for ch in ("/", "\\", "@", "_", ":")):
        return None
    if re.search(r"\d", token):
        return None
    # Match a pure trailing alpha word (allowing optional leading punctuation like "(" or quote)
    w_match = re.search(r"([A-Za-z]+)$", token)
    if not w_match:
        return None
    word = w_match.group(1)
    final = _SPELL_CHECKER.auto_fix(word)
    if not final or final == word:
        return None
    w_start = tok_match.start(1) + w_match.start(1)
    w_end = tok_match.start(1) + w_match.end(1)
    new_text = text[:w_start] + final + text[w_end:]
    new_cursor = cursor_idx + (len(final) - len(word))
    return new_text, new_cursor, word, final


def _parse_proofread_json(raw_out: str, original_text: str) -> dict | None:
    cleaned = str(raw_out or "").strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned).strip()
    try:
        parsed = json.loads(cleaned)
    except Exception:
        return None
    if not isinstance(parsed, dict):
        return None
    corrected_raw = parsed.get("corrected")
    corrected = corrected_raw.strip() if isinstance(corrected_raw, str) and corrected_raw.strip() else original_text.strip()
    orig_trimmed = original_text.strip()
    changed = corrected != orig_trimmed
    raw_issues = parsed.get("issues")
    issues: list[dict] = []
    if isinstance(raw_issues, list):
        for it in raw_issues[:10]:
            if isinstance(it, dict) and isinstance(it.get("original"), str) and isinstance(it.get("suggestion"), str):
                t = str(it.get("type") or "spelling").lower()
                if t not in ("spelling", "grammar", "punctuation"):
                    t = "spelling"
                issues.append({
                    "original": it["original"][:120],
                    "suggestion": it["suggestion"][:120],
                    "type": t,
                })
    summary = str(parsed.get("summary") or "").strip()[:180]
    if not summary:
        summary = f"Fixed {len(issues) or 1} item(s)." if changed else "Looks clean!"
    return {
        "original": orig_trimmed,
        "corrected": corrected,
        "changed": changed,
        "summary": summary,
        "issues": issues,
    }


class AdaDesktopApp:
    def __init__(self, root: tk.Tk):
        ensure_local_data_files()
        self.root = root
        self.root.title("Ada Desktop - Doc & Ada Companion")
        self._apply_window_icon(self.root)
        scr_h = max(600, self.root.winfo_screenheight())
        scr_w = max(800, self.root.winfo_screenwidth())
        init_w = min(scr_w - 40, max(960, min(1240, int(scr_w * 0.80))))
        init_h = min(scr_h - 60, max(720, min(960, int(scr_h * 0.88))))
        pos_x = max(0, (scr_w - init_w) // 2)
        pos_y = max(4, (scr_h - init_h) // 2)
        self.root.geometry(f"{init_w}x{init_h}+{pos_x}+{pos_y}")
        self.root.minsize(640, min(520, int(scr_h * 0.65)))

        self.style = ttk.Style(self.root)
        self.night_mode_var = tk.BooleanVar(value=load_night_mode_pref())

        self.ui_queue: queue.Queue = queue.Queue()
        self.api_key = load_saved_api_key()
        self.client = self._make_client(self.api_key) if self.api_key else None
        self.slm_engine = LocalSLMEngine()
        self.chat_history: list[dict] = load_local_chat_history()
        self.shared_bridge: dict = load_bridge_cache()

        self.cua_running = False
        self.cua_stop_event = threading.Event()
        self._cdp_play_running = False
        self._cdp_play_stop_event = threading.Event()
        self._cdp_last_status = "Idle (not running)"
        self._proofread_undo: dict[int, str] = {}
        self._proofread_busy = False
        self._proofread_pending: dict | None = None
        self.watch_running = False
        self.watch_stop_event = threading.Event()
        self._help_paused = False
        self._help_resume_event = threading.Event()
        self._help_answer_text = ""
        self._help_save_pb = True
        self._window_bounds = (0, 0, 0, 0)
        self._unavailable_models: set[str] = set()
        self.see_screen_var = tk.BooleanVar(value=False)
        self.voice_var = tk.BooleanVar(value=False)
        self.topmost_var = tk.BooleanVar(value=False)
        self.overnight_var = tk.BooleanVar(value=True)
        self.pause_on_stuck_var = tk.BooleanVar(value=False)
        self.help_save_pb_var = tk.BooleanVar(value=True)
        self.council_auto_var = tk.BooleanVar(value=load_council_auto_pref())
        self.game_var = tk.StringVar(value="generic")

        self._tts_lock = threading.Lock()
        self._tts_queue: queue.Queue = queue.Queue()
        self._sending = False
        self._council_busy = False
        self._last_replied_council_round = ""
        self._last_replied_council_msg_id = ""
        self._council_poll_seeded = False
        self._last_council_reply_ts = 0.0
        self._active_view = "chat"
        self._sub_view: tk.Widget | None = None
        self._view_cleanup_cb = None
        self._theme_callbacks: list = []
        self._council_refresh_cb = None
        self._slm_view_refresh_cb = None
        self._link_counter = 0
        self._last_web_sources: list[dict] = []
        self._last_web_images: list[str] = []
        self._build_ui()
        self._apply_theme()

        try:
            self.root.bind("<Escape>", self._on_escape_key)
        except Exception:
            pass

        if self.chat_history:
            self._append_system(f"Restored local Desktop chat memory ({len(self.chat_history)} message(s) saved on your PC):")
            for item in self.chat_history[-8:]:
                self._append_chat("Doc" if item["role"] == "user" else "Ada", item["text"])

        slm_cfg = load_slm_settings()
        has_local_slm = bool(
            _normalize_openai_base_url(slm_cfg.get("custom_url") or "")
            or (os.path.isfile(get_slm_server_exe_path()) and resolve_slm_model_path(slm_cfg))
        )
        if not self.api_key and slm_cfg.get("brain_mode") != "local" and not has_local_slm:
            self.root.after(200, self.prompt_for_api_key)
        elif slm_cfg.get("brain_mode") == "local" or (not self.api_key and has_local_slm):
            hw_note = f"{int(slm_cfg.get('gpu_offload_pct', 50))}% GPU mode" if (int(slm_cfg.get("gpu_offload_pct", 50)) > 0 and self.slm_engine.supports_gpu()) else "0 MB GPU VRAM"
            self._append_system(f"Ada Desktop ready in Local Offline AI mode ({hw_note})!")
        else:
            self._append_system("Ada Desktop ready! Syncing shared memories with Work Ada & Website Ada...")

        threading.Thread(target=self._tts_worker_loop, daemon=True).start()
        threading.Thread(target=self._refresh_bridge_bg, daemon=True).start()
        threading.Thread(target=self._council_poll_loop, daemon=True).start()
        self.root.after(80, self._process_ui_queue)

    def _on_escape_key(self, _event=None):
        if self._active_view != "chat" and not self._help_paused:
            self._show_chat_view()

    def _view_alive(self, widget: tk.Widget | None, view_name: str) -> bool:
        if self._active_view != view_name or widget is None:
            return False
        try:
            return bool(widget.winfo_exists())
        except Exception:
            return False

    def _ensure_min_window_size(self, min_w: int, min_h: int):
        try:
            if sys.platform == "win32" and str(self.root.state()) == "zoomed":
                return
        except Exception:
            pass
        try:
            self.root.update_idletasks()
            scr_w = max(800, self.root.winfo_screenwidth())
            scr_h = max(600, self.root.winfo_screenheight())
            target_w = min(scr_w - 32, min_w)
            target_h = min(scr_h - 56, min_h)
            cur_w = max(1, self.root.winfo_width())
            cur_h = max(1, self.root.winfo_height())
            if cur_w < target_w or cur_h < target_h:
                new_w = max(cur_w, target_w)
                new_h = max(cur_h, target_h)
                pos_x = max(0, (scr_w - new_w) // 2)
                pos_y = max(4, (scr_h - new_h) // 2)
                self.root.geometry(f"{new_w}x{new_h}+{pos_x}+{pos_y}")
        except Exception:
            pass

    def _show_chat_view(self):
        if self._view_cleanup_cb is not None:
            try:
                self._view_cleanup_cb()
            except Exception:
                pass
            self._view_cleanup_cb = None
        if self._sub_view is not None:
            try:
                self._sub_view.destroy()
            except Exception:
                pass
            self._sub_view = None
        self._theme_callbacks.clear()
        self._council_refresh_cb = None
        self._slm_view_refresh_cb = None
        self._active_view = "chat"
        if hasattr(self, "_header_frame") and not self._header_frame.winfo_ismapped():
            self._header_frame.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        if hasattr(self, "_chat_view") and not self._chat_view.winfo_ismapped():
            self._chat_view.pack(fill=tk.BOTH, expand=True)
        try:
            self.msg_entry.focus_set()
        except Exception:
            pass

    def _open_sub_page(
        self,
        view_id: str,
        title: str,
        subtitle: str = "",
        scrollable: bool = False,
        min_w: int = 920,
        min_h: int = 680,
    ):
        if self._view_cleanup_cb is not None:
            try:
                self._view_cleanup_cb()
            except Exception:
                pass
            self._view_cleanup_cb = None
        if self._sub_view is not None:
            try:
                self._sub_view.destroy()
            except Exception:
                pass
            self._sub_view = None
        self._theme_callbacks.clear()
        self._council_refresh_cb = None
        self._slm_view_refresh_cb = None

        self._ensure_min_window_size(min_w, min_h)

        if hasattr(self, "_header_frame") and self._header_frame.winfo_ismapped():
            self._header_frame.grid_remove()
        if hasattr(self, "_chat_view") and self._chat_view.winfo_ismapped():
            self._chat_view.pack_forget()

        self._active_view = view_id
        page = ttk.Frame(self._stage)
        page.pack(fill=tk.BOTH, expand=True)
        self._sub_view = page

        nav_bar = ttk.Frame(page)
        nav_bar.pack(fill=tk.X, pady=(0, 8))

        ttk.Button(
            nav_bar,
            text="← Back to Chat",
            command=self._show_chat_view,
        ).pack(side=tk.LEFT)

        ttk.Checkbutton(
            nav_bar,
            text="Night",
            variable=self.night_mode_var,
            command=self._toggle_night_mode,
        ).pack(side=tk.RIGHT, padx=(8, 0))

        title_col = ttk.Frame(nav_bar)
        title_col.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(10, 0))
        ttk.Label(title_col, text=title, font=("Segoe UI", 12, "bold")).pack(anchor="w")
        if subtitle:
            sub_lbl = ttk.Label(title_col, text=subtitle, font=("Segoe UI", 9))
            sub_lbl.pack(anchor="w")
            nav_bar.bind("<Configure>", lambda e, l=sub_lbl: l.configure(wraplength=max(260, e.width - 230)))

        ttk.Separator(page, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=(0, 8))

        if not scrollable:
            body = ttk.Frame(page)
            body.pack(fill=tk.BOTH, expand=True)
            return page, body

        pal = self._theme_palette()
        scroll_shell = ttk.Frame(page)
        scroll_shell.pack(fill=tk.BOTH, expand=True)
        vbar = ttk.Scrollbar(scroll_shell, orient=tk.VERTICAL)
        vbar.pack(side=tk.RIGHT, fill=tk.Y)
        sc_canvas = tk.Canvas(
            scroll_shell,
            bg=pal["bg"],
            highlightthickness=0,
            borderwidth=0,
            yscrollcommand=vbar.set,
        )
        sc_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vbar.configure(command=sc_canvas.yview)

        init_inner_w = max(540, (self.root.winfo_width() or 980) - 48)
        inner = ttk.Frame(sc_canvas, padding=(2, 2, 10, 10))
        win_id = sc_canvas.create_window((0, 0), window=inner, anchor="nw", width=init_inner_w)

        def _sync_scroll(_e=None):
            try:
                if sc_canvas.winfo_exists():
                    sc_canvas.configure(scrollregion=sc_canvas.bbox("all"))
            except Exception:
                pass

        def _fit_width(e):
            try:
                if sc_canvas.winfo_exists():
                    sc_canvas.itemconfigure(win_id, width=max(360, e.width))
            except Exception:
                pass

        inner.bind("<Configure>", _sync_scroll)
        sc_canvas.bind("<Configure>", _fit_width)

        def _on_wheel(e):
            try:
                if not sc_canvas.winfo_exists():
                    return
                delta = int(-1 * (e.delta / 120)) if getattr(e, "delta", 0) else 0
                if delta:
                    sc_canvas.yview_scroll(delta, "units")
            except Exception:
                pass

        def _bind_wheel(_e=None):
            try:
                sc_canvas.bind_all("<MouseWheel>", _on_wheel)
            except Exception:
                pass

        def _unbind_wheel(_e=None):
            try:
                sc_canvas.unbind_all("<MouseWheel>")
            except Exception:
                pass

        sc_canvas.bind("<Enter>", _bind_wheel)
        sc_canvas.bind("<Leave>", _unbind_wheel)
        self._view_cleanup_cb = _unbind_wheel
        self._theme_callbacks.append(lambda p, c=sc_canvas: c.configure(bg=p["bg"]))
        return page, inner

    def _build_ui(self):
        main_frame = ttk.Frame(self.root, padding=10)
        main_frame.pack(fill=tk.BOTH, expand=True)
        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(0, weight=0)
        main_frame.rowconfigure(1, weight=1, minsize=180)

        # Top Header (visible in Chat view; hidden when sub-pages take 100% of the window)
        header = ttk.Frame(main_frame)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self._header_frame = header

        hdr_top = ttk.Frame(header)
        hdr_top.pack(fill=tk.X)

        left_hdr = ttk.Frame(hdr_top)
        left_hdr.pack(side=tk.LEFT, fill=tk.X, expand=True)

        ttk.Label(
            left_hdr,
            text="Ada Desktop",
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w")

        self.status_lbl = ttk.Label(
            left_hdr,
            text="Ship Core + Desktop Companion · Zero WSL 2",
            font=("Segoe UI", 8),
        )
        self.status_lbl.pack(anchor="w")

        btn_row = ttk.Frame(hdr_top)
        btn_row.pack(side=tk.RIGHT)

        ttk.Checkbutton(
            btn_row,
            text="Night",
            variable=self.night_mode_var,
            command=self._toggle_night_mode,
        ).pack(side=tk.LEFT, padx=4)

        ttk.Checkbutton(
            btn_row,
            text="On Top",
            variable=self.topmost_var,
            command=self._toggle_topmost,
        ).pack(side=tk.LEFT, padx=4)

        ttk.Checkbutton(
            btn_row,
            text="Voice",
            variable=self.voice_var,
        ).pack(side=tk.LEFT, padx=4)

        ttk.Button(
            btn_row,
            text="Chat",
            command=self._show_chat_view,
        ).pack(side=tk.LEFT, padx=(4, 0))

        ttk.Button(
            btn_row,
            text="API Key",
            command=self.prompt_for_api_key,
        ).pack(side=tk.LEFT, padx=(4, 0))

        self.win_menu_btn = ttk.Button(
            btn_row,
            text="Files",
            command=self._open_files_dialog,
        )
        self.win_menu_btn.pack(side=tk.LEFT, padx=(4, 0))

        # Dedicated Offline AI + Direct Uninstall bar right on the Desktop window
        slm_bar = ttk.Frame(header)
        slm_bar.pack(fill=tk.X, pady=(6, 0))

        self.slm_bar_lbl = ttk.Label(
            slm_bar,
            text="",
            font=("Segoe UI", 8),
        )
        self.slm_bar_lbl.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.uninstall_slm_btn = ttk.Button(
            slm_bar,
            text="Uninstall AI",
            command=self._confirm_uninstall_slm,
        )
        self.uninstall_slm_btn.pack(side=tk.RIGHT, padx=(4, 0))

        ttk.Button(
            slm_bar,
            text="Offline AI",
            command=self._open_slm_dialog,
        ).pack(side=tk.RIGHT, padx=(4, 0))

        # Built-in 0-VRAM Desktop Games bar (works online and offline)
        games_bar = ttk.Frame(header)
        games_bar.pack(fill=tk.X, pady=(4, 0))

        ttk.Label(
            games_bar,
            text="Play with Ada (0 MB VRAM):",
            font=("Segoe UI", 8),
        ).pack(side=tk.LEFT)

        ttk.Button(
            games_bar,
            text="Tic-Tac-Toe",
            command=self._open_tictactoe_dialog,
        ).pack(side=tk.RIGHT, padx=(4, 0))

        ttk.Button(
            games_bar,
            text="Play Chess",
            command=self._open_chess_dialog,
        ).pack(side=tk.RIGHT, padx=(4, 0))

        self._refresh_slm_bar()

        # Full-window stage: fills 100% of remaining space for Chat OR any clicked view
        self._stage = ttk.Frame(main_frame)
        self._stage.grid(row=1, column=0, sticky="nsew")

        self._chat_view = ttk.Frame(self._stage)
        self._chat_view.pack(fill=tk.BOTH, expand=True)
        self._chat_view.columnconfigure(0, weight=1)
        self._chat_view.rowconfigure(0, weight=1, minsize=120)
        self._chat_view.rowconfigure(1, weight=0)
        self._chat_view.rowconfigure(2, weight=0)
        self._chat_view.rowconfigure(3, weight=0)

        # Chat Area (fluid percentage height so bottom panels never get cut off)
        chat_frame = ttk.Frame(self._chat_view)
        chat_frame.grid(row=0, column=0, sticky="nsew", pady=(0, 8))
        chat_frame.pack_propagate(False)

        win_bg = "SystemWindow" if sys.platform == "win32" else "#ffffff"
        win_fg = "SystemWindowText" if sys.platform == "win32" else "#111827"

        chat_scroll = ttk.Scrollbar(chat_frame)
        chat_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.chat_box = tk.Text(
            chat_frame,
            wrap=tk.WORD,
            height=6,
            width=32,
            bg=win_bg,
            fg=win_fg,
            insertbackground=win_fg,
            relief=tk.SUNKEN,
            borderwidth=1,
            padx=10,
            pady=8,
            font=("Segoe UI", 10),
            state=tk.DISABLED,
            yscrollcommand=chat_scroll.set,
        )
        self.chat_box.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        chat_scroll.configure(command=self.chat_box.yview)

        self.chat_box.tag_config("doc_name", foreground="#15803d", font=("Segoe UI", 9, "bold"))
        self.chat_box.tag_config("ada_name", foreground="#005fb8", font=("Segoe UI", 9, "bold"))
        self.chat_box.tag_config("sys_msg", foreground="#52525b", font=("Segoe UI", 8, "italic"))
        self.chat_box.tag_config("help_msg", foreground="#b45309", font=("Segoe UI", 9, "bold"))
        self.chat_box.tag_config("body", foreground=win_fg, font=("Segoe UI", 10))
        self.chat_box.tag_config("src_hdr", foreground="#52525b", font=("Segoe UI", 8, "bold"))
        self.chat_box.tag_config("src_link", foreground="#2563eb", underline=True, font=("Segoe UI", 8))

        # Inline Pause & Ask-for-Help Hook Panel (shown automatically when CUA stalls or asks a question)
        self.help_frame = ttk.LabelFrame(self._chat_view, text="Ada Paused - Needs Your Help", padding=8)
        self.help_question_lbl = ttk.Label(
            self.help_frame,
            text="",
            wraplength=420,
            justify=tk.LEFT,
            font=("Segoe UI", 9, "bold"),
        )
        self.help_question_lbl.pack(fill=tk.X, pady=(0, 6))
        self.help_frame.bind(
            "<Configure>",
            lambda e: self.help_question_lbl.configure(wraplength=max(240, e.width - 28)),
        )

        help_input_row = ttk.Frame(self.help_frame)
        help_input_row.pack(fill=tk.X, pady=(0, 6))

        self.help_entry = ttk.Entry(help_input_row, font=("Segoe UI", 9))
        self.help_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        self.help_entry.bind("<Return>", lambda _e: self._resume_from_help(save_tip=True))
        self._attach_proofread_to_entry(self.help_entry, inline=False)

        ttk.Checkbutton(
            help_input_row,
            text="Save to Playbook",
            variable=self.help_save_pb_var,
        ).pack(side=tk.RIGHT)

        help_btn_row = ttk.Frame(self.help_frame)
        help_btn_row.pack(fill=tk.X)

        ttk.Button(
            help_btn_row,
            text="Save & Resume CUA",
            command=lambda: self._resume_from_help(save_tip=True),
        ).pack(side=tk.LEFT)

        ttk.Button(
            help_btn_row,
            text="Resume (No Tip)",
            command=lambda: self._resume_from_help(save_tip=False),
        ).pack(side=tk.LEFT, padx=(6, 0))

        ttk.Button(
            help_btn_row,
            text="Edit Playbook...",
            command=self._open_playbook_dialog,
        ).pack(side=tk.LEFT, padx=(6, 0))

        ttk.Button(
            help_btn_row,
            text="Stop CUA",
            command=self._stop_cua_from_help,
        ).pack(side=tk.RIGHT)

        # Chat Input Card
        input_card = ttk.LabelFrame(self._chat_view, text="Chat & Memory", padding=8)
        input_card.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        self.input_card = input_card

        opt_row = ttk.Frame(input_card)
        opt_row.pack(fill=tk.X, pady=(0, 4))

        ttk.Checkbutton(
            opt_row,
            text="Let Ada see my screen (or ask in chat)",
            variable=self.see_screen_var,
        ).pack(side=tk.LEFT)

        ttk.Button(
            opt_row,
            text="New Chat",
            command=self._start_new_chat,
        ).pack(side=tk.RIGHT)

        ttk.Button(
            opt_row,
            text="Memories",
            command=self._open_memories_dialog,
        ).pack(side=tk.RIGHT, padx=(0, 4))

        ttk.Button(
            opt_row,
            text="Playbook",
            command=self._open_playbook_dialog,
        ).pack(side=tk.RIGHT, padx=(0, 4))

        bridge_row = ttk.Frame(input_card)
        bridge_row.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(
            bridge_row,
            text="Work Ada:",
            font=("Segoe UI", 8),
        ).pack(side=tk.LEFT)

        ttk.Button(
            bridge_row,
            text="Council",
            command=self._open_council_dialog,
        ).pack(side=tk.RIGHT, padx=(4, 0))

        ttk.Button(
            bridge_row,
            text="Sync Updates",
            command=self._manual_sync,
        ).pack(side=tk.RIGHT)

        ttk.Button(
            bridge_row,
            text="Send Chats",
            command=self._send_memories_clicked,
        ).pack(side=tk.RIGHT, padx=(0, 4))

        ttk.Button(
            bridge_row,
            text="Send Playbook",
            command=self._send_playbook_clicked,
        ).pack(side=tk.RIGHT, padx=(0, 4))

        entry_row = ttk.Frame(input_card)
        entry_row.pack(fill=tk.X)

        self.msg_entry = tk.Text(
            entry_row,
            height=2,
            wrap=tk.WORD,
            font=("Segoe UI", 10),
            bg=win_bg,
            fg=win_fg,
            insertbackground=win_fg,
            relief=tk.SOLID,
            borderwidth=1,
            highlightthickness=1,
            highlightbackground="#c7c7cc",
            highlightcolor="#005fb8",
            padx=6,
            pady=4,
            undo=True,
        )
        self.msg_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))
        self._theme_callbacks.append(
            lambda p, w=self.msg_entry: w.configure(
                bg=p["field"],
                fg=p["fg"],
                insertbackground=p["fg"],
                highlightbackground=p["border"],
                highlightcolor=p["ada_tag"],
            )
        )
        def _on_chat_return(event):
            if event.state & 0x0001:  # Shift+Enter -> newline
                return None
            self.send_chat()
            return "break"
        self.msg_entry.bind("<Return>", _on_chat_return)
        self._attach_proofread_to_entry(self.msg_entry, inline=True)

        self.send_btn = ttk.Button(
            entry_row,
            text="Send",
            command=self.send_chat,
        )
        self.send_btn.pack(side=tk.RIGHT)

        # CUA Game Control Panel
        cua_card = ttk.LabelFrame(self._chat_view, text="Desktop Hands (CUA · F12 Stops)", padding=8)
        cua_card.grid(row=3, column=0, sticky="ew")

        cua_top = ttk.Frame(cua_card)
        cua_top.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(
            cua_top,
            text="Profile:",
            font=("Segoe UI", 8),
        ).pack(side=tk.LEFT)

        profile_menu = ttk.Combobox(
            cua_top,
            textvariable=self.game_var,
            values=["generic", "chess", "browser_chat", "pokemon", "poker", "mtga", "tiberian_sun", "ff7"],
            state="readonly",
            width=13,
        )
        profile_menu.pack(side=tk.LEFT, padx=(4, 0))

        ttk.Checkbutton(
            cua_top,
            text="Overnight pace",
            variable=self.overnight_var,
        ).pack(side=tk.RIGHT)

        ttk.Checkbutton(
            cua_top,
            text="Pause if stuck",
            variable=self.pause_on_stuck_var,
        ).pack(side=tk.RIGHT, padx=(0, 8))

        cua_modes = ttk.Frame(cua_card)
        cua_modes.pack(fill=tk.X, pady=(0, 6))

        ttk.Button(
            cua_modes,
            text="Browser Chat (Big Sis)",
            command=self._activate_browser_chat_preset,
        ).pack(side=tk.LEFT)

        ttk.Button(
            cua_modes,
            text="Chess CUA",
            command=self._activate_chess_cua_preset,
        ).pack(side=tk.LEFT, padx=(6, 0))

        ttk.Button(
            cua_modes,
            text="Game / Generic Mode",
            command=self._activate_generic_cua_preset,
        ).pack(side=tk.LEFT, padx=(6, 0))

        cua_bot = ttk.Frame(cua_card)
        cua_bot.pack(fill=tk.X)

        self.goal_entry = ttk.Entry(cua_bot, font=("Segoe UI", 9))
        self.goal_entry.insert(0, "Play cleanly and help Doc toward the goal.")
        self.goal_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8), ipady=2)
        self._attach_proofread_to_entry(self.goal_entry, inline=False)

        self.cua_btn = ttk.Button(
            cua_bot,
            text="Start CUA",
            command=self.toggle_cua,
        )
        self.cua_btn.pack(side=tk.RIGHT)

        self.watch_btn = ttk.Button(
            cua_bot,
            text="Watch Me",
            command=self.toggle_watch_me,
        )
        self.watch_btn.pack(side=tk.RIGHT, padx=(0, 6))

    def _activate_browser_chat_preset(self):
        self.game_var.set("browser_chat")
        self.goal_entry.delete(0, tk.END)
        self.goal_entry.insert(
            0,
            "Have a friendly conversation with Big Sister AI in the separate browser window. Never touch AI Studio.",
        )
        self._append_system(
            "Browser Chat preset ready! Click your separate Gemini / Big Sister AI browser window, then press Start CUA (F12 stops anytime)."
        )
        self.status_lbl.configure(text="Ready: Browser Chat (Big Sis) preset loaded")

    def _activate_chess_cua_preset(self):
        self.game_var.set("chess")
        self.goal_entry.delete(0, tk.END)
        self.goal_entry.insert(
            0,
            "Play clean legal chess on the open chess board. Wait on the opponent's turn and click piece then target square.",
        )
        self._append_system(
            "Chess CUA preset ready! Click your open Chess window (Chess.com, Lichess, or Windows Chess), then press Start CUA — or click 'Play Chess' above to play directly with Ada offline/online."
        )
        self.status_lbl.configure(text="Ready: Chess CUA preset loaded")

    def _activate_generic_cua_preset(self):
        self.game_var.set("generic")
        self.goal_entry.delete(0, tk.END)
        self.goal_entry.insert(0, "Play cleanly and help Doc toward the goal.")
        self._append_system("Switched CUA back to Game / Generic mode.")
        self.status_lbl.configure(text="Ready: Game / Generic CUA preset loaded")

    def _toggle_topmost(self):
        self.root.attributes("-topmost", self.topmost_var.get())

    @staticmethod
    def _apply_window_icon(win: tk.Misc):
        ico = get_icon_path()
        if ico:
            try:
                win.iconbitmap(ico)
            except Exception:
                pass

    def _open_local_path(self, target_path: str, label: str = "item", parent_win: tk.Misc | None = None) -> bool:
        try:
            ensure_local_data_files()
            if os.path.abspath(target_path) == os.path.abspath(get_chat_txt_path()):
                sync_readable_history_txt(self.chat_history)
            resolved = os.path.abspath(target_path)
            if not os.path.exists(resolved):
                msg = f"{label} was not found at {resolved}"
                self._append_system(msg)
                messagebox.showwarning("File Not Found", msg, parent=parent_win or self.root)
                return False

            if sys.platform == "win32":
                if os.path.isdir(resolved):
                    try:
                        os.startfile(resolved)
                    except OSError:
                        subprocess.Popen(["explorer", resolved])
                elif resolved.lower().endswith((".json", ".txt")):
                    subprocess.Popen(["notepad.exe", resolved])
                else:
                    try:
                        os.startfile(resolved)
                    except OSError:
                        subprocess.Popen(["notepad.exe", resolved])
            elif sys.platform == "darwin":
                subprocess.Popen(["open", resolved])
            else:
                subprocess.Popen(["xdg-open", resolved])
            return True
        except Exception as err:
            self._append_system(f"Couldn't open {label}: {err}")
            try:
                messagebox.showerror("Couldn't Open File", f"Could not open {label}:\n{err}", parent=parent_win or self.root)
            except Exception:
                pass
            return False

    def _pin_desktop_shortcut(self, parent_win: tk.Misc | None = None) -> str | None:
        try:
            lnk_path = create_windows_desktop_shortcut()
            self._append_system(f"Pinned 'Ada Desktop' shortcut with custom icon right on your Desktop: {lnk_path}")
            self.status_lbl.configure(text="Desktop shortcut pinned!")
            messagebox.showinfo(
                "Desktop Shortcut Created",
                f"Pinned 'Ada Desktop' straight to your Desktop with Ada's custom icon!\n\nSaved at:\n{lnk_path}\n\nNext time you can launch Ada directly from your Desktop without any console window.",
                parent=parent_win or self.root,
            )
            return lnk_path
        except Exception as err:
            self._append_system(f"Couldn't create Desktop shortcut: {err}")
            try:
                messagebox.showerror("Shortcut Error", f"Couldn't create Desktop shortcut:\n{err}", parent=parent_win or self.root)
            except Exception:
                pass
            return None

    def _pin_data_folder_shortcut(self, parent_win: tk.Misc | None = None) -> str | None:
        try:
            lnk_path = create_windows_folder_shortcut()
            self._append_system(f"Pinned 'Ada Data Folder' shortcut to your Desktop: {lnk_path}")
            self.status_lbl.configure(text="Data folder shortcut pinned!")
            messagebox.showinfo(
                "Folder Shortcut Created",
                f"Pinned 'Ada Data Folder' straight to your Desktop!\n\nIt opens:\n{get_data_dir()}\n\nShortcut saved at:\n{lnk_path}",
                parent=parent_win or self.root,
            )
            return lnk_path
        except Exception as err:
            self._append_system(f"Couldn't create folder shortcut: {err}")
            try:
                messagebox.showerror("Folder Shortcut Error", f"Couldn't create folder shortcut:\n{err}", parent=parent_win or self.root)
            except Exception:
                pass
            return None

    def _open_files_dialog(self):
        data_dir = ensure_local_data_files()
        sync_readable_history_txt(self.chat_history)
        _page, wrap = self._open_sub_page(
            "files",
            "Ada Files & Desktop Shortcuts",
            f"Folder: {data_dir}",
            scrollable=True,
        )

        status_var = tk.StringVar(
            value="All local files are linked directly to your AdaData folder (and safely backed up)."
        )

        def _open_with_status(path: str, label: str):
            ok = self._open_local_path(path, label, parent_win=self.root)
            if ok:
                status_var.set(f"Opened {label}: {os.path.basename(path) or path}")

        shortcuts_card = ttk.LabelFrame(wrap, text="Folder & Windows Desktop Links", padding=8)
        shortcuts_card.pack(fill=tk.X, pady=(0, 10))

        top_sc_row = ttk.Frame(shortcuts_card)
        top_sc_row.pack(fill=tk.X, pady=(0, 6))

        ttk.Button(
            top_sc_row,
            text="Open AdaData Folder",
            command=lambda: _open_with_status(data_dir, "AdaData Folder"),
        ).pack(side=tk.LEFT, fill=tk.X, expand=True)

        ttk.Button(
            top_sc_row,
            text="Open App Folder",
            command=lambda: _open_with_status(os.path.dirname(os.path.abspath(__file__)), "App Folder"),
        ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(6, 0))

        bot_sc_row = ttk.Frame(shortcuts_card)
        bot_sc_row.pack(fill=tk.X)

        def _do_pin_app():
            lnk = self._pin_desktop_shortcut(parent_win=self.root)
            if lnk:
                status_var.set(f"Pinned Desktop shortcut: {lnk}")

        def _do_pin_folder():
            lnk = self._pin_data_folder_shortcut(parent_win=self.root)
            if lnk:
                status_var.set(f"Pinned folder shortcut: {lnk}")

        ttk.Button(
            bot_sc_row,
            text="Pin 'Ada Desktop' Icon to Desktop",
            command=_do_pin_app,
        ).pack(side=tk.LEFT, fill=tk.X, expand=True)

        ttk.Button(
            bot_sc_row,
            text="Pin 'AdaData' Folder to Desktop",
            command=_do_pin_folder,
        ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(6, 0))

        files_card = ttk.LabelFrame(wrap, text="Linked Files Inside AdaData\\", padding=8)
        files_card.pack(fill=tk.X, pady=(0, 8))

        file_specs = [
            ("chat_history.txt", "Readable Chat Log (plain text)", get_chat_txt_path()),
            ("chat_history.json", "Active Chat Memory", get_chat_history_path()),
            ("chat_history_backup.json", "Archived Chats Backup (New Chat)", get_chat_backup_path()),
            ("memories.json", "Saved Local Memories", get_memories_path()),
            ("bridge_cache.json", "Cached Shared Bridge (Offline Recall)", get_bridge_cache_path()),
            ("offline_sync_queue.json", "Offline Outbox Waiting to Sync", get_offline_queue_path()),
            ("AdaPlaybook.json", "Game Playbook Rules", get_playbook_path()),
            ("config.json", "Local Settings (API Key, SLM & Night Mode)", get_config_path()),
        ]

        for fname, desc, fpath in file_specs:
            row = ttk.Frame(files_card)
            row.pack(fill=tk.X, pady=3)
            info_txt = f"{fname} — {desc}"
            if os.path.exists(fpath):
                try:
                    sz = os.path.getsize(fpath)
                    info_txt = f"{fname} ({sz} B) — {desc}"
                except Exception:
                    pass
            ttk.Label(row, text=info_txt, font=("Segoe UI", 9)).pack(side=tk.LEFT, fill=tk.X, expand=True)
            ttk.Button(
                row,
                text="Open",
                width=8,
                command=lambda p=fpath, lbl=fname: _open_with_status(p, lbl),
            ).pack(side=tk.RIGHT)

        bottom_bar = ttk.Frame(wrap)
        bottom_bar.pack(fill=tk.X, pady=(4, 0))
        ttk.Label(
            bottom_bar,
            textvariable=status_var,
            font=("Segoe UI", 8),
        ).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(bottom_bar, text="Back to Chat", command=self._show_chat_view).pack(side=tk.RIGHT, padx=(8, 0))

    def _toggle_night_mode(self):
        enabled = bool(self.night_mode_var.get())
        save_night_mode_pref(enabled)
        self._apply_theme()

    @staticmethod
    def _set_win_dark_titlebar(win: tk.Misc, dark: bool):
        if sys.platform != "win32":
            return
        try:
            win.update_idletasks()
            hwnd = ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
            val = ctypes.c_int(1 if dark else 0)
            for attr in (20, 19):
                ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd,
                    attr,
                    ctypes.byref(val),
                    ctypes.sizeof(val),
                )
        except Exception:
            pass

    def _theme_palette(self) -> dict[str, str]:
        if self.night_mode_var.get():
            return {
                "bg": "#202020",
                "card": "#2b2b2b",
                "field": "#191919",
                "fg": "#f3f3f3",
                "muted": "#a1a1aa",
                "border": "#3f3f46",
                "btn": "#323232",
                "btn_hover": "#3f3f46",
                "btn_press": "#27272a",
                "select_bg": "#005fb8",
                "doc_tag": "#4ade80",
                "ada_tag": "#60a5fa",
                "sys_tag": "#9ca3af",
                "help_tag": "#fbbf24",
            }
        win_bg = "SystemWindow" if sys.platform == "win32" else "#ffffff"
        win_fg = "SystemWindowText" if sys.platform == "win32" else "#111827"
        root_bg = "SystemButtonFace" if sys.platform == "win32" else "#f3f4f6"
        return {
            "bg": root_bg,
            "card": root_bg,
            "field": win_bg,
            "fg": win_fg,
            "muted": "#52525b",
            "border": "#d4d4d8",
            "btn": root_bg,
            "btn_hover": "#e5e7eb",
            "btn_press": "#d1d5db",
            "select_bg": "#0078d7",
            "doc_tag": "#15803d",
            "ada_tag": "#005fb8",
            "sys_tag": "#52525b",
            "help_tag": "#b45309",
        }

    def _apply_theme(self):
        dark = bool(self.night_mode_var.get())
        pal = self._theme_palette()
        themes = self.style.theme_names()

        if dark:
            if "clam" in themes:
                self.style.theme_use("clam")
            self.root.configure(bg=pal["bg"])
            self.style.configure(".", background=pal["bg"], foreground=pal["fg"], bordercolor=pal["border"], darkcolor=pal["bg"], lightcolor=pal["border"], troughcolor=pal["field"], focuscolor=pal["ada_tag"])
            self.style.configure("TFrame", background=pal["bg"])
            self.style.configure("TLabel", background=pal["bg"], foreground=pal["fg"])
            self.style.configure("TLabelframe", background=pal["bg"], foreground=pal["fg"], bordercolor=pal["border"], relief=tk.GROOVE)
            self.style.configure("TLabelframe.Label", background=pal["bg"], foreground=pal["ada_tag"], font=("Segoe UI", 9, "bold"))
            self.style.configure("TCheckbutton", background=pal["bg"], foreground=pal["fg"], indicatorbackground=pal["field"], indicatorforeground=pal["fg"])
            self.style.map("TCheckbutton", background=[("active", pal["bg"])], indicatorbackground=[("selected", pal["select_bg"]), ("active", pal["btn_hover"])])
            self.style.configure("TRadiobutton", background=pal["bg"], foreground=pal["fg"], indicatorbackground=pal["field"], indicatorforeground=pal["fg"])
            self.style.map("TRadiobutton", background=[("active", pal["bg"])], indicatorbackground=[("selected", pal["select_bg"]), ("active", pal["btn_hover"])])
            self.style.configure("TButton", background=pal["btn"], foreground=pal["fg"], bordercolor=pal["border"], padding=(8, 4))
            self.style.map("TButton", background=[("pressed", pal["btn_press"]), ("active", pal["btn_hover"]), ("disabled", pal["bg"])], foreground=[("disabled", pal["muted"])])
            self.style.configure("TEntry", fieldbackground=pal["field"], foreground=pal["fg"], insertcolor=pal["fg"], bordercolor=pal["border"])
            self.style.configure("TCombobox", fieldbackground=pal["field"], background=pal["btn"], foreground=pal["fg"], arrowcolor=pal["fg"], bordercolor=pal["border"])
            self.style.map("TCombobox", fieldbackground=[("readonly", pal["field"])], foreground=[("readonly", pal["fg"])], selectbackground=[("readonly", pal["select_bg"])], selectforeground=[("readonly", "#ffffff")])
            self.style.configure("Horizontal.TProgressbar", background=pal["select_bg"], troughcolor=pal["field"], bordercolor=pal["border"])
            self.style.configure("Vertical.TScrollbar", background=pal["btn"], troughcolor=pal["field"], bordercolor=pal["border"], arrowcolor=pal["fg"])
            self.style.map("Vertical.TScrollbar", background=[("active", pal["btn_hover"])])
            self.root.option_add("*TCombobox*Listbox.background", pal["field"])
            self.root.option_add("*TCombobox*Listbox.foreground", pal["fg"])
            self.root.option_add("*TCombobox*Listbox.selectBackground", pal["select_bg"])
            self.root.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")
        else:
            if sys.platform == "win32":
                if "vista" in themes:
                    self.style.theme_use("vista")
                elif "xpnative" in themes:
                    self.style.theme_use("xpnative")
            elif "clam" in themes:
                self.style.theme_use("clam")
            self.root.configure(bg=pal["bg"])
            self.style.configure("TLabelframe.Label", font=("Segoe UI", 9, "bold"))
            self.root.option_clear()

        if hasattr(self, "chat_box"):
            self.chat_box.configure(
                bg=pal["field"],
                fg=pal["fg"],
                insertbackground=pal["fg"],
                selectbackground=pal["select_bg"],
                selectforeground="#ffffff",
            )
            self.chat_box.tag_config("doc_name", foreground=pal["doc_tag"], font=("Segoe UI", 9, "bold"))
            self.chat_box.tag_config("ada_name", foreground=pal["ada_tag"], font=("Segoe UI", 9, "bold"))
            self.chat_box.tag_config("sys_msg", foreground=pal["sys_tag"], font=("Segoe UI", 8, "italic"))
            self.chat_box.tag_config("help_msg", foreground=pal["help_tag"], font=("Segoe UI", 9, "bold"))
            self.chat_box.tag_config("body", foreground=pal["fg"], font=("Segoe UI", 10))
            self.chat_box.tag_config("src_hdr", foreground=pal["sys_tag"], font=("Segoe UI", 8, "bold"))
            self.chat_box.tag_config("src_link", foreground="#60a5fa" if dark else "#2563eb", underline=True, font=("Segoe UI", 8))

        for cb in list(self._theme_callbacks):
            try:
                cb(pal)
            except Exception:
                pass

        self.root.after(20, lambda: self._set_win_dark_titlebar(self.root, dark))

    def prompt_for_api_key(self):
        _page, body = self._open_sub_page(
            "apikey",
            "Gemini API Key Setup",
            "Saved locally in AdaData\\config.json & AppData (never leaves your PC).",
            scrollable=False,
        )
        card = ttk.LabelFrame(body, text="Paste Your Gemini API Key", padding=12)
        card.pack(fill=tk.X, pady=(4, 10))

        key_var = tk.StringVar(value=self.api_key or "")
        show_var = tk.BooleanVar(value=False)
        status_var = tk.StringVar(
            value="Key is currently saved and active." if self.api_key else "No Gemini API key saved yet (you can still use 100% Offline AI)."
        )

        entry = ttk.Entry(card, textvariable=key_var, show="*", font=("Segoe UI", 10))
        entry.pack(fill=tk.X, pady=(0, 8), ipady=3)
        entry.focus_set()

        def _toggle_show():
            entry.configure(show="" if show_var.get() else "*")

        ttk.Checkbutton(card, text="Show API Key", variable=show_var, command=_toggle_show).pack(anchor="w", pady=(0, 8))
        ttk.Label(card, textvariable=status_var, font=("Segoe UI", 8)).pack(anchor="w", pady=(0, 10))

        def _save_key(_ev=None):
            val = key_var.get().strip()
            if not val:
                status_var.set("Paste a valid Gemini API key first, or click Back to Chat.")
                return
            self.api_key = val
            save_api_key(self.api_key)
            self.client = self._make_client(self.api_key)
            self._working_chat_model = None
            self._working_cua_model = None
            self._unavailable_models.clear()
            self._append_system("API key saved locally in AdaData (and backed up in AppData). Ada is ready!")
            self._show_chat_view()

        entry.bind("<Return>", _save_key)
        row = ttk.Frame(card)
        row.pack(fill=tk.X)
        ttk.Button(row, text="Save API Key", command=_save_key).pack(side=tk.LEFT)
        ttk.Button(row, text="Back to Chat", command=self._show_chat_view).pack(side=tk.RIGHT)

    def _insert_text_with_links(self, box, text: str, base_tag: str = "body", link_tag: str = "src_link"):
        token_re = re.compile(
            r'\[([^\]\n]+)\]\((https?://[^\s<>()]+)\)|(https?://[^\s<>()]+[^\s<>().,;:!?\'"\]])',
            flags=re.IGNORECASE,
        )
        pos = 0
        for m in token_re.finditer(text):
            if m.start() > pos:
                box.insert(tk.END, text[pos:m.start()], base_tag)
            label = m.group(1) or m.group(3)
            url = (m.group(2) or m.group(3) or "").strip()
            if url.startswith(("https://", "http://")):
                self._link_counter += 1
                tag_name = f"inline_link_{self._link_counter}"
                box.insert(tk.END, label, (link_tag, tag_name))
                box.tag_bind(tag_name, "<Button-1>", lambda _e, u=url: webbrowser.open(u))
                box.tag_bind(tag_name, "<Enter>", lambda _e, b=box: b.configure(cursor="hand2"))
                box.tag_bind(tag_name, "<Leave>", lambda _e, b=box: b.configure(cursor=""))
            else:
                box.insert(tk.END, m.group(0), base_tag)
            pos = m.end()
        if pos < len(text):
            box.insert(tk.END, text[pos:], base_tag)

    @staticmethod
    def _extract_links_from_text(text: str) -> tuple[list[dict], list[str]]:
        links: list[dict] = []
        images: list[str] = []
        seen_l: set[str] = set()
        seen_i: set[str] = set()
        token_re = re.compile(
            r'\[([^\]\n]+)\]\((https?://[^\s<>()]+)\)|(https?://[^\s<>()]+[^\s<>().,;:!?\'"\]])',
            flags=re.IGNORECASE,
        )
        for m in token_re.finditer(text or ""):
            label = (m.group(1) or "").strip()
            url = (m.group(2) or m.group(3) or "").strip().rstrip(".,;:!?'\"")[:600]
            if not url.startswith(("https://", "http://")):
                continue
            if re.search(r"\.(?:png|jpe?g|webp|gif)(?:\?|$)", url, flags=re.IGNORECASE):
                if url not in seen_i and len(images) < 4:
                    seen_i.add(url)
                    images.append(url)
            elif url not in seen_l and len(links) < 5:
                seen_l.add(url)
                links.append({"title": (label or url)[:90], "url": url})
        return links, images

    def _append_chat(self, speaker: str, text: str, sources: list[dict] | None = None):
        self.chat_box.configure(state=tk.NORMAL)
        if speaker == "Doc":
            self.chat_box.insert(tk.END, "Doc: ", "doc_name")
        else:
            self.chat_box.insert(tk.END, "Ada: ", "ada_name")
        self._insert_text_with_links(self.chat_box, text.strip(), "body", "src_link")
        self.chat_box.insert(tk.END, "\n", "body")
        clean_sources = []
        for s in (sources or [])[:5]:
            if not isinstance(s, dict):
                continue
            url = str(s.get("url") or "").strip()
            if not (url.startswith("https://") or url.startswith("http://")):
                continue
            title = str(s.get("title") or url).strip()[:90]
            clean_sources.append((title, url))
        if clean_sources:
            self.chat_box.insert(tk.END, "Sources: ", "src_hdr")
            for idx, (title, url) in enumerate(clean_sources):
                self._link_counter += 1
                tag_name = f"web_link_{self._link_counter}"
                self.chat_box.insert(tk.END, title, ("src_link", tag_name))
                self.chat_box.tag_bind(tag_name, "<Button-1>", lambda _e, u=url: webbrowser.open(u))
                self.chat_box.tag_bind(tag_name, "<Enter>", lambda _e: self.chat_box.configure(cursor="hand2"))
                self.chat_box.tag_bind(tag_name, "<Leave>", lambda _e: self.chat_box.configure(cursor=""))
                if idx < len(clean_sources) - 1:
                    self.chat_box.insert(tk.END, "  ·  ", "src_hdr")
            self.chat_box.insert(tk.END, "\n", "body")
        self.chat_box.insert(tk.END, "\n", "body")
        self.chat_box.see(tk.END)
        self.chat_box.configure(state=tk.DISABLED)

    def _append_system(self, text: str, tag: str = "sys_msg"):
        self.chat_box.configure(state=tk.NORMAL)
        self.chat_box.insert(tk.END, f"[{text}]\n\n", tag)
        self.chat_box.see(tk.END)
        self.chat_box.configure(state=tk.DISABLED)

    def _start_new_chat(self):
        if self._sending:
            return
        with _chat_hist_lock:
            snapshot = list(self.chat_history)
            self.chat_history = []
            save_local_chat_history([])
        if snapshot:
            try:
                backup_path = get_chat_backup_path()
                existing = _read_json_safe(backup_path, list) or []
                existing.extend(snapshot)
                if _write_json_safe(backup_path, existing):
                    _mirror_to_backup("chat_history_backup.json", json_data=existing)
            except Exception:
                pass
        self.chat_box.configure(state=tk.NORMAL)
        self.chat_box.delete("1.0", tk.END)
        self.chat_box.configure(state=tk.DISABLED)
        self._append_system("Fresh chat started (previous messages backed up on your PC).")

    def _show_help_panel(self, question: str):
        self._help_paused = True
        self.help_question_lbl.configure(text=question)
        self.help_entry.delete(0, tk.END)
        self.help_save_pb_var.set(True)
        if not self.help_frame.winfo_ismapped():
            self.help_frame.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        self.cua_btn.configure(text="Stop (Paused)")
        try:
            self.root.deiconify()
            self.root.lift()
            self.help_entry.focus_set()
        except Exception:
            pass
        if sys.platform == "win32" and winsound is not None:
            try:
                winsound.MessageBeep(winsound.MB_ICONASTERISK)
            except Exception:
                pass

    def _hide_help_panel(self):
        self._help_paused = False
        if self.help_frame.winfo_ismapped():
            self.help_frame.grid_remove()
        if self.cua_running:
            self.cua_btn.configure(text="Stop (F12)")

    def _resume_from_help(self, save_tip: bool = True):
        if not self._help_paused:
            return
        self._help_answer_text = self.help_entry.get().strip()
        self._help_save_pb = bool(save_tip and self.help_save_pb_var.get())
        self._hide_help_panel()
        self._help_resume_event.set()

    def _stop_cua_from_help(self):
        self._help_answer_text = ""
        self._hide_help_panel()
        self.cua_stop_event.set()
        self._help_resume_event.set()

    def _process_ui_queue(self):
        try:
            while True:
                kind, payload = self.ui_queue.get_nowait()
                if kind == "chat":
                    if len(payload) == 3:
                        speaker, text, sources = payload
                        self._append_chat(speaker, text, sources)
                    else:
                        speaker, text = payload
                        self._append_chat(speaker, text)
                elif kind == "sys":
                    self._append_system(payload)
                elif kind == "help_ask":
                    self._show_help_panel(payload)
                elif kind == "help_clear":
                    self._hide_help_panel()
                elif kind == "status":
                    self.status_lbl.configure(text=payload)
                elif kind == "cua_state":
                    running = payload
                    self.cua_running = running
                    if running:
                        self.cua_btn.configure(text="Stop (F12)")
                    else:
                        self._hide_help_panel()
                        self.cua_btn.configure(text="Start CUA")
                elif kind == "watch_state":
                    running = payload
                    self.watch_running = running
                    if running:
                        self.watch_btn.configure(text="Stop Watch")
                    else:
                        self.watch_btn.configure(text="Watch Me")
                elif kind == "enable_send":
                    self.send_btn.configure(state=tk.NORMAL)
                elif kind == "set_clipboard":
                    clip_text, done_evt, ok_box = payload
                    try:
                        self.root.clipboard_clear()
                        self.root.clipboard_append(clip_text)
                        self.root.update()
                        ok_box["ok"] = True
                    except Exception:
                        ok_box["ok"] = False
                    finally:
                        done_evt.set()
                elif kind == "council_refresh":
                    if self._council_refresh_cb is not None and self._active_view == "council":
                        try:
                            self._council_refresh_cb(payload)
                        except Exception:
                            pass
                elif kind == "slm_bar_refresh":
                    self._refresh_slm_bar()
                    if self._slm_view_refresh_cb is not None and self._active_view == "slm":
                        try:
                            self._slm_view_refresh_cb()
                        except Exception:
                            pass
        except queue.Empty:
            pass
        if self.watch_running:
            try:
                self._window_bounds = (
                    self.root.winfo_rootx(),
                    self.root.winfo_rooty(),
                    self.root.winfo_width(),
                    self.root.winfo_height(),
                )
            except Exception:
                pass
        self.root.after(80, self._process_ui_queue)

    def _refresh_bridge_bg(self):
        synced_count, pending_count = flush_offline_sync_queue()
        live = _try_fetch_live_bridge()
        if live is not None:
            self.shared_bridge = live
            notes_count = len(live.get("workAdaNotes", []))
            web_count = len(live.get("websiteChatRecent", []))
            if synced_count > 0:
                self.ui_queue.put(("sys", f"Synced {synced_count} queued offline turn(s) back to Work Ada!"))
            extra = f" · {pending_count} offline queued" if pending_count else ""
            self.ui_queue.put(("status", f"Memory Synced · {notes_count} Work notes · {web_count} Web turns{extra}"))
        else:
            cached = load_bridge_cache()
            self.shared_bridge = cached
            notes_count = len(cached.get("workAdaNotes", []))
            extra = f" · {pending_count} turn(s) queued for reconnect" if pending_count else ""
            self.ui_queue.put(("status", f"Offline Cache Active · {notes_count} Work notes{extra}"))

    def _manual_sync(self):
        self.ui_queue.put(("status", "Syncing shared memory..."))
        threading.Thread(target=self._refresh_bridge_bg, daemon=True).start()

    def _refresh_slm_bar(self):
        if not hasattr(self, "slm_bar_lbl") or not hasattr(self, "uninstall_slm_btn"):
            return
        installed = has_local_slm_installed()
        exe_ok = os.path.isfile(get_slm_server_exe_path())
        cfg = load_slm_settings()
        model_ok = bool(resolve_slm_model_path(cfg))
        if exe_ok and model_ok:
            if self.slm_engine.is_running():
                if self.slm_engine._loaded_gpu_layers > 0:
                    state_txt = f"Offline AI: Awake ({self.slm_engine._loaded_gpu_pct}% GPU + RAM · auto-sleeps)"
                else:
                    state_txt = "Offline AI: Awake in RAM (0 VRAM · auto-sleeps)"
            else:
                gpu_pct = int(cfg.get("gpu_offload_pct", 50))
                if gpu_pct > 0 and self.slm_engine.supports_gpu():
                    state_txt = f"Offline AI: Ready (Asleep · {gpu_pct}% GPU mode)"
                else:
                    state_txt = "Offline AI: Ready (Asleep · 0 RAM / 0 VRAM)"
        elif installed:
            state_txt = "Offline AI: Partial files on PC"
        else:
            state_txt = "Offline AI: Not installed (Gemini Cloud active)"
        self.slm_bar_lbl.configure(text=state_txt)
        self.uninstall_slm_btn.configure(state=tk.NORMAL if installed else tk.DISABLED)

    def _confirm_uninstall_slm(self, parent_win: tk.Misc | None = None) -> bool:
        if not has_local_slm_installed():
            messagebox.showinfo(
                "Nothing to Uninstall",
                "No offline AI engine or model files are currently installed on your PC.",
                parent=parent_win or self.root,
            )
            self._refresh_slm_bar()
            return False

        ok = messagebox.askyesno(
            "Uninstall Offline AI?",
            "Remove the local offline AI engine and Gemma model files from your PC?\n\n"
            "Your local memories, chat logs, Playbook tips, and Gemini API key will NOT be touched.",
            parent=parent_win or self.root,
        )
        if not ok:
            return False

        try:
            count, freed_mb = uninstall_local_slm(self.slm_engine)
            self._refresh_slm_bar()
            msg_done = f"Uninstalled Offline AI ({count} file(s), freed {freed_mb:.0f} MB). Memories & chats kept safely on PC."
            self._append_system(msg_done)
            self.status_lbl.configure(text="Offline AI uninstalled (Gemini Cloud active)")
            messagebox.showinfo("Offline AI Uninstalled", msg_done, parent=parent_win or self.root)
            return True
        except Exception as err:
            messagebox.showerror("Uninstall Error", f"Couldn't remove some files:\n{err}", parent=parent_win or self.root)
            return False

    def _open_slm_dialog(self):
        page, wrap = self._open_sub_page(
            "slm",
            "Offline AI — Google Gemma 4 (RX 580 Vulkan GPU + System RAM)",
            "Runs Gemma 4 offline on your RX 580 + System RAM, auto-sleeps after 8 min idle so VRAM stays 0 MB before games, and syncs offline chats back to Work Ada.",
            scrollable=True,
            min_w=1040,
            min_h=740,
        )

        cfg = load_slm_settings()
        preset_keys = list(SLM_PRESET_MODELS.keys())
        preset_labels = [SLM_PRESET_MODELS[k]["label"] for k in preset_keys]
        cur_preset = cfg.get("model_preset") if cfg.get("model_preset") in SLM_PRESET_MODELS else "gemma4-e2b"

        mode_var = tk.StringVar(value=cfg.get("brain_mode", "hybrid"))
        gpu_pct_var = tk.IntVar(value=int(cfg.get("gpu_offload_pct", 50)))
        preset_label_var = tk.StringVar(value=SLM_PRESET_MODELS[cur_preset]["label"])
        model_path_var = tk.StringVar(value=cfg.get("model_path", ""))
        custom_url_var = tk.StringVar(value=cfg.get("custom_url", ""))
        progress_var = tk.DoubleVar(value=0.0)
        progress_text_var = tk.StringVar(value="Ready.")

        # Responsive 2-column grid for all settings & status cards so everything fits cleanly inside 100% of the window
        cols_grid = ttk.Frame(wrap)
        cols_grid.pack(fill=tk.X, pady=(0, 10))
        cols_grid.columnconfigure(0, weight=1, uniform="slm_col")
        cols_grid.columnconfigure(1, weight=1, uniform="slm_col")

        left_col = ttk.Frame(cols_grid)
        right_col = ttk.Frame(cols_grid)
        layout_state = {"mode": None}

        def _arrange_slm_cols(width: int):
            target = "two" if width >= 780 else "one"
            if layout_state["mode"] == target:
                return
            layout_state["mode"] = target
            left_col.grid_forget()
            right_col.grid_forget()
            if target == "two":
                cols_grid.columnconfigure(0, weight=1, uniform="slm_col")
                cols_grid.columnconfigure(1, weight=1, uniform="slm_col")
                left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
                right_col.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
            else:
                cols_grid.columnconfigure(0, weight=1, uniform="")
                cols_grid.columnconfigure(1, weight=0, uniform="")
                left_col.grid(row=0, column=0, sticky="ew", pady=(0, 8))
                right_col.grid(row=1, column=0, sticky="ew")

        _arrange_slm_cols(max(820, (self.root.winfo_width() or 1040) - 48))

        # Left Column: Brain Mode + GPU Acceleration
        mode_card = ttk.LabelFrame(left_col, text="Brain Mode", padding=10)
        mode_card.pack(fill=tk.X, pady=(0, 10))

        for val, lbl_txt in (
            ("hybrid", "Hybrid — Gemini online, Gemma 4 offline (Recommended)"),
            ("gemini", "Gemini Cloud Only"),
            ("local", "Offline AI Only — Force local Gemma 4 brain"),
        ):
            ttk.Radiobutton(mode_card, text=lbl_txt, value=val, variable=mode_var).pack(anchor="w", pady=3)

        gpu_card = ttk.LabelFrame(left_col, text="GPU Acceleration (RX 580 Vulkan + System RAM)", padding=10)
        gpu_card.pack(fill=tk.BOTH, expand=True)

        for g_val, g_lbl in (
            (50, "50% Split — Half on RX 580 VRAM + Half in RAM"),
            (100, "100% GPU — Full model on RX 580 (~3.4 GB on E2B)"),
            (0, "0% GPU — CPU & RAM only (0 MB VRAM touched)"),
        ):
            ttk.Radiobutton(gpu_card, text=g_lbl, value=g_val, variable=gpu_pct_var).pack(anchor="w", pady=3)

        # Right Column: Live System Status + Offline Model & Server Options
        status_card = ttk.LabelFrame(right_col, text="Live System Status", padding=10)
        status_card.pack(fill=tk.X, pady=(0, 10))
        engine_lbl = ttk.Label(status_card, text="", font=("Segoe UI", 9))
        engine_lbl.pack(anchor="w", pady=2)
        model_lbl = ttk.Label(status_card, text="", font=("Segoe UI", 9))
        model_lbl.pack(anchor="w", pady=2)
        runner_lbl = ttk.Label(status_card, text="", font=("Segoe UI", 9))
        runner_lbl.pack(anchor="w", pady=2)
        queue_lbl = ttk.Label(status_card, text="", font=("Segoe UI", 9))
        queue_lbl.pack(anchor="w", pady=2)

        def _wrap_status_labels(e):
            w = max(240, e.width - 24)
            for lb in (engine_lbl, model_lbl, runner_lbl, queue_lbl):
                lb.configure(wraplength=w)

        status_card.bind("<Configure>", _wrap_status_labels)

        def refresh_status():
            self._refresh_slm_bar()
            if not self._view_alive(page, "slm"):
                return
            live_cfg = load_slm_settings()
            exe_p = get_slm_server_exe_path()
            exe_ok = os.path.isfile(exe_p)
            has_vk_dll = os.path.isfile(os.path.join(get_slm_engine_dir(), "ggml-vulkan.dll")) if exe_ok else False
            vk_devs = self.slm_engine.detect_vulkan_devices(exe_p) if exe_ok else []
            want_gpu = int(gpu_pct_var.get()) > 0
            if exe_ok:
                if vk_devs:
                    eng_kind = f"Vulkan GPU Ready ({vk_devs[0][0]}: {vk_devs[0][1][:48]})"
                elif has_vk_dll:
                    eng_kind = "Vulkan DLL present (no active Vulkan GPU detected — CPU fallback)"
                else:
                    eng_kind = "CPU-only binary (NO Vulkan GPU DLL! Click 'Install / Update Offline AI' below)" if want_gpu else "CPU-only"
                engine_lbl.configure(text=f"Engine: {eng_kind}")
            else:
                engine_lbl.configure(text=f"Engine (llama-server.exe): Not installed yet ({get_slm_engine_dir()})")
            resolved_gguf = resolve_slm_model_path(live_cfg)
            mmproj_gguf = resolve_slm_mmproj_path(live_cfg, resolved_gguf)
            if resolved_gguf and os.path.isfile(resolved_gguf):
                mb = os.path.getsize(resolved_gguf) / (1024 * 1024)
                vis_note = " + Offline Vision" if mmproj_gguf else ""
                model_lbl.configure(text=f"Offline Model: {os.path.basename(resolved_gguf)} ({mb:.0f} MB{vis_note})")
            else:
                model_lbl.configure(text="Offline Model: Not installed yet")
            runner_lbl.configure(text=f"Live Runner: {self.slm_engine.status_summary()}")
            q_len = len(load_offline_sync_queue())
            queue_lbl.configure(text=f"Offline Outbox Queue: {q_len} turn(s) waiting to sync to Work Ada")
            uninstall_dlg_btn.configure(state=tk.NORMAL if has_local_slm_installed() else tk.DISABLED)

        self._slm_view_refresh_cb = refresh_status

        model_card = ttk.LabelFrame(right_col, text="Offline Model & Server Options", padding=10)
        model_card.pack(fill=tk.BOTH, expand=True)

        p_row = ttk.Frame(model_card)
        p_row.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(p_row, text="Google Model:", font=("Segoe UI", 9), width=15).pack(side=tk.LEFT)
        preset_combo = ttk.Combobox(p_row, textvariable=preset_label_var, values=preset_labels, state="readonly")
        preset_combo.pack(side=tk.LEFT, fill=tk.X, expand=True)

        m_row = ttk.Frame(model_card)
        m_row.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(m_row, text="GGUF Path (opt):", font=("Segoe UI", 9), width=15).pack(side=tk.LEFT)
        ttk.Entry(m_row, textvariable=model_path_var, font=("Segoe UI", 9)).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))

        def browse_gguf():
            chosen = filedialog.askopenfilename(
                parent=self.root,
                title="Select Local GGUF Model",
                initialdir=get_slm_models_dir(),
                filetypes=[("GGUF Models", "*.gguf"), ("All Files", "*.*")],
            )
            if chosen:
                model_path_var.set(chosen)

        ttk.Button(m_row, text="Browse...", command=browse_gguf).pack(side=tk.RIGHT)

        u_row = ttk.Frame(model_card)
        u_row.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(u_row, text="Custom URL (opt):", font=("Segoe UI", 9), width=15).pack(side=tk.LEFT)
        ttk.Entry(u_row, textvariable=custom_url_var, font=("Segoe UI", 9)).pack(side=tk.LEFT, fill=tk.X, expand=True)

        def selected_preset_key() -> str:
            sel_lbl = preset_label_var.get()
            for k in preset_keys:
                if SLM_PRESET_MODELS[k]["label"] == sel_lbl:
                    return k
            return "gemma4-e2b"

        def apply_settings(silent: bool = False) -> dict:
            saved = save_slm_settings({
                "brain_mode": mode_var.get(),
                "model_preset": selected_preset_key(),
                "model_path": model_path_var.get().strip(),
                "custom_url": custom_url_var.get().strip(),
                "gpu_offload_pct": int(gpu_pct_var.get()),
            })
            refresh_status()
            if not silent:
                gpu_txt = f"{saved['gpu_offload_pct']}% GPU" if saved["gpu_offload_pct"] > 0 else "0% GPU (CPU Only)"
                progress_text_var.set(f"Settings saved (Mode: {saved['brain_mode']}, {gpu_txt}).")
            return saved

        ttk.Button(model_card, text="Save Settings", command=apply_settings).pack(anchor="e")

        # Bottom Full-Width Card: Installer, Uninstall, Test & Sleep Controls
        inst_card = ttk.LabelFrame(wrap, text="Install, Uninstall, Test & Sleep Controls", padding=10)
        inst_card.pack(fill=tk.X, pady=(0, 6))

        pbar = ttk.Progressbar(inst_card, variable=progress_var, maximum=100.0)
        pbar.pack(fill=tk.X, pady=(0, 6))
        prog_lbl = ttk.Label(inst_card, textvariable=progress_text_var, font=("Segoe UI", 9))
        prog_lbl.pack(anchor="w", pady=(0, 8))
        inst_card.bind("<Configure>", lambda e: prog_lbl.configure(wraplength=max(280, e.width - 28)))

        cancel_evt = threading.Event()
        installing_box = {"active": False}

        def start_install():
            if installing_box["active"]:
                cancel_evt.set()
                progress_text_var.set("Cancelling download...")
                return
            saved = apply_settings(silent=True)
            preset_key = saved["model_preset"]
            preset_info = SLM_PRESET_MODELS[preset_key]
            want_gpu = int(saved.get("gpu_offload_pct", 50)) > 0
            cancel_evt.clear()
            installing_box["active"] = True
            install_btn.configure(text="Cancel Download")
            progress_var.set(0.0)
            progress_text_var.set(
                "Checking GitHub for official llama.cpp Windows Vulkan GPU release..."
                if want_gpu
                else "Checking GitHub for official llama.cpp Windows CPU release..."
            )

            def _ui(fn):
                try:
                    if self._view_alive(page, "slm"):
                        self.root.after(0, fn)
                except Exception:
                    pass

            def _worker():
                try:
                    exe_path = get_slm_server_exe_path()
                    need_engine_upgrade = want_gpu and os.path.isfile(exe_path) and (not self.slm_engine.supports_gpu(exe_path))
                    if (not os.path.isfile(exe_path)) or need_engine_upgrade:
                        if need_engine_upgrade:
                            self.slm_engine.stop()
                            time.sleep(0.25)
                            try:
                                for old_fn in os.listdir(get_slm_engine_dir()):
                                    if old_fn.lower().endswith((".exe", ".dll", ".zip", ".log")):
                                        os.remove(os.path.join(get_slm_engine_dir(), old_fn))
                            except Exception:
                                pass
                        tag, asset_name, dl_url = find_llama_cpp_win_asset(prefer_gpu=want_gpu)
                        zip_dest = os.path.join(get_slm_engine_dir(), asset_name)
                        kind_lbl = "Vulkan GPU engine" if "vulkan" in asset_name.lower() else "CPU engine"
                        _ui(lambda: progress_text_var.set(f"Downloading {asset_name} ({tag})..."))

                        def _on_zip_prog(done: int, total: int):
                            pct = (done * 100.0 / total) if total > 0 else 15.0
                            mb_done = done / (1024 * 1024)
                            mb_tot = total / (1024 * 1024) if total else 0
                            txt = f"Downloading {kind_lbl}: {mb_done:.1f} / {mb_tot:.1f} MB" if total else f"Downloading {kind_lbl}: {mb_done:.1f} MB"
                            _ui(lambda p=pct, t=txt: (progress_var.set(min(99.0, p)), progress_text_var.set(t)))

                        download_file_atomic(dl_url, zip_dest, progress_cb=_on_zip_prog, cancel_event=cancel_evt)
                        _ui(lambda: progress_text_var.set("Extracting llama-server.exe & runtime DLLs..."))
                        install_llama_server_from_zip(zip_dest, get_slm_engine_dir())
                        try:
                            os.remove(zip_dest)
                        except Exception:
                            pass

                    model_dest = os.path.join(get_slm_models_dir(), preset_info["filename"])
                    if not os.path.isfile(model_dest):
                        _ui(lambda: (progress_var.set(0.0), progress_text_var.set(f"Downloading {preset_info['filename']}...")))

                        def _on_mod_prog(done: int, total: int):
                            pct = (done * 100.0 / total) if total > 0 else 5.0
                            mb_done = done / (1024 * 1024)
                            mb_tot = total / (1024 * 1024) if total else 0
                            txt = f"Downloading model: {mb_done:.0f} / {mb_tot:.0f} MB" if total else f"Downloading model: {mb_done:.0f} MB"
                            _ui(lambda p=pct, t=txt: (progress_var.set(min(99.0, p)), progress_text_var.set(t)))

                        download_file_atomic(preset_info["url"], model_dest, progress_cb=_on_mod_prog, cancel_event=cancel_evt)

                    mm_fn = preset_info.get("mmproj_filename") or ""
                    mm_url = preset_info.get("mmproj_url") or ""
                    if mm_fn and mm_url:
                        mm_dest = os.path.join(get_slm_models_dir(), mm_fn)
                        if not os.path.isfile(mm_dest):
                            _ui(lambda: (progress_var.set(0.0), progress_text_var.set(f"Downloading offline screen vision ({mm_fn})...")))

                            def _on_mm_prog(done: int, total: int):
                                pct = (done * 100.0 / total) if total > 0 else 5.0
                                mb_done = done / (1024 * 1024)
                                mb_tot = total / (1024 * 1024) if total else 0
                                txt = f"Downloading screen vision: {mb_done:.0f} / {mb_tot:.0f} MB" if total else f"Downloading screen vision: {mb_done:.0f} MB"
                                _ui(lambda p=pct, t=txt: (progress_var.set(min(99.0, p)), progress_text_var.set(t)))

                            download_file_atomic(mm_url, mm_dest, progress_cb=_on_mm_prog, cancel_event=cancel_evt)

                    def _done_ok():
                        pct_lbl = int(saved.get("gpu_offload_pct", 50))
                        hw_note = f"{pct_lbl}% Vulkan GPU + RAM" if (want_gpu and self.slm_engine.supports_gpu()) else "System RAM (0 VRAM)"
                        progress_var.set(100.0)
                        progress_text_var.set(f"Ready! {preset_info['filename']} + Vision ({hw_note}).")
                        refresh_status()
                        self.ui_queue.put(("sys", f"Offline AI ready ({preset_info['filename']} + Vision · {hw_note})!"))

                    _ui(_done_ok)
                except Exception as err:
                    _ui(lambda e=str(err): progress_text_var.set(f"Install stopped: {e[:160]}"))
                finally:
                    installing_box["active"] = False
                    _ui(lambda: (install_btn.configure(text="Install / Update Offline AI"), refresh_status()))

            threading.Thread(target=_worker, daemon=True).start()

        def uninstall_from_dlg():
            if installing_box["active"]:
                cancel_evt.set()
            if self._confirm_uninstall_slm(parent_win=self.root):
                model_path_var.set("")
                mode_var.set("hybrid")
                progress_var.set(0.0)
                progress_text_var.set("Offline AI removed from your PC. Memories & chat history kept safe.")
                refresh_status()

        def test_offline_reply():
            saved = apply_settings(silent=True)
            want_gpu = int(saved.get("gpu_offload_pct", 50)) > 0
            if want_gpu and os.path.isfile(get_slm_server_exe_path()) and not self.slm_engine.supports_gpu():
                progress_text_var.set("Your current engine is CPU-only (missing ggml-vulkan.dll)! Click 'Install / Update Offline AI' above first.")
                return
            hw_lbl = f"{saved.get('gpu_offload_pct', 50)}% GPU + RAM" if want_gpu else "System RAM (0 VRAM)"
            progress_text_var.set(f"Waking Gemma 4 ({hw_lbl}) & testing quick reply...")

            def _w():
                t0 = time.monotonic()
                try:
                    base_url = self.slm_engine.ensure_running(saved)
                    ans = self.slm_engine.chat_completion(
                        base_url,
                        [
                            {"role": "system", "content": "You are Desktop Ada, Doc's warm genuine companion on his Windows PC. Reply in 1-2 short natural sentences."},
                            {"role": "user", "content": "Hey Ada, testing your offline brain—how does it feel?"},
                        ],
                        max_tokens=160,
                    )
                    dt = time.monotonic() - t0
                    if self._view_alive(page, "slm"):
                        self.root.after(0, lambda a=ans, s=dt: (refresh_status(), progress_text_var.set(f"Replied in {s:.1f}s: {a[:200]}")))
                except Exception as err:
                    if self._view_alive(page, "slm"):
                        self.root.after(0, lambda e=str(err): (refresh_status(), progress_text_var.set(f"Test failed: {e[:180]}")))

            threading.Thread(target=_w, daemon=True).start()

        def flush_now():
            progress_text_var.set("Flushing offline outbox to Work Ada...")

            def _w():
                synced, rem = flush_offline_sync_queue()
                if self._view_alive(page, "slm"):
                    self.root.after(0, lambda: (
                        refresh_status(),
                        progress_text_var.set(
                            f"Synced {synced} turn(s) to Work Ada ({rem} remaining)."
                            if synced
                            else ("Outbox is already clean." if rem == 0 else f"Still offline ({rem} turn(s) queued safely).")
                        ),
                    ))

            threading.Thread(target=_w, daemon=True).start()

        def unload_slm():
            self.slm_engine.stop()
            refresh_status()
            progress_text_var.set("Put Offline AI to sleep (0 MB GPU & 0 MB RAM used).")

        act_row1 = ttk.Frame(inst_card)
        act_row1.pack(fill=tk.X, pady=(0, 6))
        install_btn = ttk.Button(act_row1, text="Install / Update Offline AI", command=start_install)
        install_btn.pack(side=tk.LEFT, fill=tk.X, expand=True)
        uninstall_dlg_btn = ttk.Button(act_row1, text="Uninstall Offline AI", command=uninstall_from_dlg)
        uninstall_dlg_btn.pack(side=tk.RIGHT, padx=(8, 0))

        act_row2 = ttk.Frame(inst_card)
        act_row2.pack(fill=tk.X)
        ttk.Button(act_row2, text="Test Offline Reply", command=test_offline_reply).pack(side=tk.LEFT)
        ttk.Button(act_row2, text="Flush Offline Sync", command=flush_now).pack(side=tk.LEFT, padx=(6, 0))
        ttk.Button(act_row2, text="Sleep (Free GPU & RAM)", command=unload_slm).pack(side=tk.LEFT, padx=(6, 0))
        ttk.Button(act_row2, text="Back to Chat", command=self._show_chat_view).pack(side=tk.RIGHT)

        wrap.bind("<Configure>", lambda e: _arrange_slm_cols(e.width))
        refresh_status()

    def _open_chess_dialog(self):
        if ada_chess is None:
            messagebox.showerror(
                "Chess Engine Missing",
                "chess_engine.py was not found next to ada_desktop.py. Re-download the Desktop Ada zip from Work Ada.",
                parent=self.root,
            )
            return

        page, outer = self._open_sub_page(
            "chess",
            "Chess vs. Ada · Full Rules (0 MB VRAM)",
            "Standard chess rules (castling, en passant, promotion, check/checkmate) running 100% inside this window.",
            scrollable=False,
        )

        GLYPHS = {
            ("w", "k"): "♔", ("w", "q"): "♕", ("w", "r"): "♖", ("w", "b"): "♗", ("w", "n"): "♘", ("w", "p"): "♙",
            ("b", "k"): "♚", ("b", "q"): "♛", ("b", "r"): "♜", ("b", "b"): "♝", ("b", "n"): "♞", ("b", "p"): "♟",
        }
        VAL_MAP = {"p": 1, "n": 3, "b": 3, "r": 5, "q": 9, "k": 0}
        PAD = 20
        metrics = {"sq": 56}

        state_box = {
            "state": ada_chess.create_initial_game_state(),
            "undo_stack": [],
            "san_log": [],
            "doc_color": "w",
            "flipped": False,
            "selected": None,
            "hint_move": None,
            "last_move": None,
            "ai_busy": False,
            "game_token": 0,
            "pending_promo_moves": None,
        }

        diff_var = tk.StringVar(value="tactical")
        side_var = tk.StringVar(value="White (Doc)")
        status_var = tk.StringVar(value="Your move (White) — click a piece to play.")
        mat_var = tk.StringVar(value="Material: Even")

        top_bar = ttk.Frame(outer)
        top_bar.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(top_bar, text="Ada Strength:", font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT)
        diff_combo = ttk.Combobox(
            top_bar,
            textvariable=diff_var,
            values=["casual", "tactical", "core"],
            state="readonly",
            width=9,
        )
        diff_combo.pack(side=tk.LEFT, padx=(4, 10))

        ttk.Label(top_bar, text="You Play:", font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT)
        side_combo = ttk.Combobox(
            top_bar,
            textvariable=side_var,
            values=["White (Doc)", "Black (Doc)"],
            state="readonly",
            width=12,
        )
        side_combo.pack(side=tk.LEFT, padx=(4, 8))

        # Inline Pawn Promotion Bar (shown cleanly above the board without any popup)
        promo_bar = ttk.LabelFrame(outer, text="Choose Pawn Promotion Piece", padding=6)
        promo_row = ttk.Frame(promo_bar)
        promo_row.pack(fill=tk.X)

        body = ttk.Frame(outer)
        body.pack(fill=tk.BOTH, expand=True)

        left_col = ttk.Frame(body)
        left_col.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))

        canvas = tk.Canvas(
            left_col,
            width=metrics["sq"] * 8 + PAD * 2,
            height=metrics["sq"] * 8 + PAD * 2,
            bg="#1e293b",
            highlightthickness=1,
            highlightbackground="#334155",
        )
        canvas.pack(anchor="center")

        status_lbl = ttk.Label(left_col, textvariable=status_var, font=("Segoe UI", 9, "bold"))
        status_lbl.pack(anchor="w", pady=(6, 0))
        ttk.Label(left_col, textvariable=mat_var, font=("Segoe UI", 8)).pack(anchor="w")

        right_col = ttk.Frame(body, width=185)
        right_col.pack(side=tk.RIGHT, fill=tk.Y)
        right_col.pack_propagate(False)

        ttk.Label(right_col, text="Moves (SAN)", font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(0, 4))
        moves_txt = scrolledtext.ScrolledText(
            right_col,
            width=22,
            height=18,
            font=("Consolas", 9),
            state=tk.DISABLED,
            wrap=tk.WORD,
        )
        moves_txt.pack(fill=tk.BOTH, expand=True)

        def ada_side() -> str:
            return "b" if state_box["doc_color"] == "w" else "w"

        def sq_to_xy(idx: int) -> tuple[int, int]:
            sq_sz = metrics["sq"]
            r, c = ada_chess.idx_to_rc(idx)
            vr = (7 - r) if state_box["flipped"] else r
            vc = (7 - c) if state_box["flipped"] else c
            return PAD + vc * sq_sz, PAD + vr * sq_sz

        def xy_to_sq(x: int, y: int) -> int | None:
            sq_sz = metrics["sq"]
            vc = (x - PAD) // sq_sz
            vr = (y - PAD) // sq_sz
            if not (0 <= vc < 8 and 0 <= vr < 8):
                return None
            r = (7 - vr) if state_box["flipped"] else vr
            c = (7 - vc) if state_box["flipped"] else vc
            return ada_chess.rc_to_idx(r, c)

        def refresh_moves_and_status():
            st = state_box["state"]
            gs = ada_chess.get_game_status(st)

            w_pts = sum(VAL_MAP[p.type] for p in st.board if p and p.color == "w")
            b_pts = sum(VAL_MAP[p.type] for p in st.board if p and p.color == "b")
            diff = w_pts - b_pts
            if diff == 0:
                mat_var.set("Material: Even")
            elif diff > 0:
                mat_var.set(f"Material: White +{diff}")
            else:
                mat_var.set(f"Material: Black +{-diff}")

            moves_txt.configure(state=tk.NORMAL)
            moves_txt.delete("1.0", tk.END)
            san_list = state_box["san_log"]
            lines = []
            for i in range(0, len(san_list), 2):
                num = i // 2 + 1
                w_san = san_list[i]
                b_san = san_list[i + 1] if i + 1 < len(san_list) else ""
                lines.append(f"{num:>2}. {w_san:<8} {b_san}".rstrip())
            moves_txt.insert("1.0", "\n".join(lines) if lines else "(No moves yet)")
            moves_txt.see(tk.END)
            moves_txt.configure(state=tk.DISABLED)

            if state_box["pending_promo_moves"] is not None:
                status_var.set("Choose a promotion piece above to finish your move.")
            elif gs.over:
                if gs.result == "checkmate":
                    win_who = "Doc" if gs.winner == state_box["doc_color"] else "Ada"
                    status_var.set(f"Checkmate! {win_who} wins!")
                else:
                    status_var.set(f"Draw ({gs.reason}).")
            elif state_box["ai_busy"]:
                status_var.set("Ada is thinking on CPU (0 MB VRAM)...")
            else:
                turn_who = "Your move" if st.turn == state_box["doc_color"] else "Ada's turn"
                side_name = "White" if st.turn == "w" else "Black"
                chk = " · CHECK!" if gs.in_check else ""
                status_var.set(f"{turn_who} ({side_name}){chk}")

        def draw_board():
            sq_sz = metrics["sq"]
            board_px = sq_sz * 8
            canvas.configure(width=board_px + PAD * 2, height=board_px + PAD * 2)
            canvas.delete("all")
            st = state_box["state"]
            gs = ada_chess.get_game_status(st)
            check_king_sq = ada_chess.find_king_square(st.board, st.turn) if gs.in_check else -1
            legal_for_sel = []
            if state_box["selected"] is not None:
                legal_for_sel = [
                    m for m in ada_chess.generate_legal_moves(st) if m.from_sq == state_box["selected"]
                ]
            legal_targets = {m.to_sq: m for m in legal_for_sel}

            for v in range(8):
                file_idx = (7 - v) if state_box["flipped"] else v
                rank_num = (v + 1) if state_box["flipped"] else (8 - v)
                cx = PAD + v * sq_sz + sq_sz // 2
                cy = PAD + v * sq_sz + sq_sz // 2
                f_ch = "abcdefgh"[file_idx]
                r_ch = str(rank_num)
                canvas.create_text(cx, PAD // 2, text=f_ch, fill="#94a3b8", font=("Segoe UI", 8, "bold"))
                canvas.create_text(cx, PAD + board_px + PAD // 2, text=f_ch, fill="#94a3b8", font=("Segoe UI", 8, "bold"))
                canvas.create_text(PAD // 2, cy, text=r_ch, fill="#94a3b8", font=("Segoe UI", 8, "bold"))
                canvas.create_text(PAD + board_px + PAD // 2, cy, text=r_ch, fill="#94a3b8", font=("Segoe UI", 8, "bold"))

            piece_pt = max(16, int(sq_sz * 0.54))
            dot_r = max(5, int(sq_sz * 0.14))
            for idx in range(64):
                r, c = ada_chess.idx_to_rc(idx)
                is_light = (r + c) % 2 == 0
                fill = "#ebecd0" if is_light else "#779556"
                if state_box["last_move"] and idx in (state_box["last_move"].from_sq, state_box["last_move"].to_sq):
                    fill = "#f5f682" if is_light else "#baca44"
                if state_box["hint_move"] and idx in (state_box["hint_move"].from_sq, state_box["hint_move"].to_sq):
                    fill = "#bae6fd" if is_light else "#38bdf8"
                if state_box["selected"] == idx:
                    fill = "#fde047"
                if idx == check_king_sq:
                    fill = "#ef4444"

                x0, y0 = sq_to_xy(idx)
                canvas.create_rectangle(x0, y0, x0 + sq_sz, y0 + sq_sz, fill=fill, outline="")

                p = st.board[idx]
                if p is not None:
                    glyph = GLYPHS[(p.color, p.type)]
                    px, py = x0 + sq_sz // 2, y0 + sq_sz // 2
                    if p.color == "w":
                        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                            canvas.create_text(px + dx, py + dy, text=glyph, fill="#1e293b", font=("Segoe UI Symbol", piece_pt))
                        canvas.create_text(px, py, text=glyph, fill="#ffffff", font=("Segoe UI Symbol", piece_pt))
                    else:
                        canvas.create_text(px, py, text=glyph, fill="#111827", font=("Segoe UI Symbol", piece_pt))

                if idx in legal_targets:
                    cx, cy = x0 + sq_sz // 2, y0 + sq_sz // 2
                    if st.board[idx] is not None or legal_targets[idx].is_en_passant:
                        canvas.create_oval(x0 + 4, y0 + 4, x0 + sq_sz - 4, y0 + sq_sz - 4, outline="#0f766e", width=3)
                    else:
                        canvas.create_oval(cx - dot_r, cy - dot_r, cx + dot_r, cy + dot_r, fill="#0f766e", outline="")

            refresh_moves_and_status()

        def _resize_chess(e):
            avail_w = max(240, e.width - 210 - PAD * 2)
            avail_h = max(240, e.height - 96 - PAD * 2)
            new_sq = max(30, min(68, min(avail_w, avail_h) // 8))
            status_lbl.configure(wraplength=max(240, e.width - 210))
            if new_sq != metrics["sq"]:
                metrics["sq"] = new_sq
                draw_board()

        outer.bind("<Configure>", _resize_chess)

        def trigger_ada_move():
            st = state_box["state"]
            gs = ada_chess.get_game_status(st)
            if gs.over or st.turn != ada_side() or state_box["ai_busy"]:
                return
            state_box["ai_busy"] = True
            token = state_box["game_token"]
            diff = diff_var.get() or "tactical"
            draw_board()

            def _worker():
                mv = ada_chess.pick_ada_chess_move(st, diff)
                def _apply():
                    if not self._view_alive(page, "chess") or token != state_box["game_token"]:
                        return
                    state_box["ai_busy"] = False
                    if mv is None:
                        draw_board()
                        return
                    san = ada_chess.move_to_san(state_box["state"], mv)
                    state_box["undo_stack"].append((state_box["state"], list(state_box["san_log"]), state_box["last_move"]))
                    state_box["state"] = ada_chess.apply_move(state_box["state"], mv, track_history=True)
                    state_box["san_log"].append(san)
                    state_box["last_move"] = mv
                    state_box["selected"] = None
                    state_box["hint_move"] = None
                    draw_board()
                    gs_after = ada_chess.get_game_status(state_box["state"])
                    if gs_after.over:
                        if gs_after.result == "checkmate":
                            note = f"Checkmate with {san}, Doc! Good game!"
                        else:
                            note = f"Draw by {gs_after.reason} ({san})!"
                        self._append_chat("Ada", note)
                        self._speak_async(note)
                    elif gs_after.in_check:
                        self._append_system(f"Chess vs. Ada: Ada played {san} (Check!)")
                self.root.after(120, _apply)

            threading.Thread(target=_worker, daemon=True).start()

        def _commit_doc_move(st, chosen_mv):
            promo_bar.pack_forget()
            state_box["pending_promo_moves"] = None
            san = ada_chess.move_to_san(st, chosen_mv)
            state_box["undo_stack"].append((st, list(state_box["san_log"]), state_box["last_move"]))
            state_box["state"] = ada_chess.apply_move(st, chosen_mv, track_history=True)
            state_box["san_log"].append(san)
            state_box["last_move"] = chosen_mv
            state_box["selected"] = None
            state_box["hint_move"] = None
            draw_board()
            gs_after = ada_chess.get_game_status(state_box["state"])
            if gs_after.over:
                if gs_after.result == "checkmate":
                    note = f"Nice checkmate with {san}, Doc! You got me!"
                else:
                    note = f"Draw by {gs_after.reason}!"
                self._append_chat("Ada", note)
                self._speak_async(note)
            else:
                trigger_ada_move()

        def _show_inline_promotion(st, matching_moves):
            state_box["pending_promo_moves"] = matching_moves
            for child in promo_row.winfo_children():
                child.destroy()
            for code, title in (("q", "Queen"), ("r", "Rook"), ("b", "Bishop"), ("n", "Knight")):
                glyph = GLYPHS[(st.turn, code)]
                mv_match = next((m for m in matching_moves if m.promotion == code), matching_moves[0])
                ttk.Button(
                    promo_row,
                    text=f"{glyph} {title}",
                    command=lambda s=st, mv=mv_match: _commit_doc_move(s, mv),
                ).pack(side=tk.LEFT, padx=4)
            promo_bar.pack(fill=tk.X, pady=(0, 6), before=body)
            refresh_moves_and_status()

        def on_board_click(event):
            if state_box["ai_busy"] or state_box["pending_promo_moves"] is not None:
                return
            st = state_box["state"]
            if st.turn != state_box["doc_color"]:
                return
            gs = ada_chess.get_game_status(st)
            if gs.over:
                return
            sq = xy_to_sq(event.x, event.y)
            if sq is None:
                return

            sel = state_box["selected"]
            legal = ada_chess.generate_legal_moves(st)
            if sel is not None:
                matching = [m for m in legal if m.from_sq == sel and m.to_sq == sq]
                if matching:
                    if any(m.promotion is not None for m in matching):
                        _show_inline_promotion(st, matching)
                        return
                    _commit_doc_move(st, matching[0])
                    return

            p = st.board[sq]
            if p is not None and p.color == state_box["doc_color"]:
                state_box["selected"] = None if sel == sq else sq
                state_box["hint_move"] = None
            else:
                state_box["selected"] = None
            draw_board()

        canvas.bind("<Button-1>", on_board_click)

        def new_game(_evt=None):
            promo_bar.pack_forget()
            state_box["pending_promo_moves"] = None
            doc_c = "b" if "Black" in side_var.get() else "w"
            state_box["game_token"] += 1
            state_box["state"] = ada_chess.create_initial_game_state()
            state_box["undo_stack"] = []
            state_box["san_log"] = []
            state_box["doc_color"] = doc_c
            state_box["flipped"] = (doc_c == "b")
            state_box["selected"] = None
            state_box["hint_move"] = None
            state_box["last_move"] = None
            state_box["ai_busy"] = False
            draw_board()
            if doc_c == "b":
                trigger_ada_move()

        side_combo.bind("<<ComboboxSelected>>", new_game)

        def undo_move():
            if state_box["ai_busy"] or not state_box["undo_stack"]:
                return
            promo_bar.pack_forget()
            state_box["pending_promo_moves"] = None
            st, s_log, l_mv = state_box["undo_stack"].pop()
            while st.turn != state_box["doc_color"] and state_box["undo_stack"]:
                st, s_log, l_mv = state_box["undo_stack"].pop()
            state_box["state"] = st
            state_box["san_log"] = s_log
            state_box["last_move"] = l_mv
            state_box["selected"] = None
            state_box["hint_move"] = None
            draw_board()

        def flip_board():
            state_box["flipped"] = not state_box["flipped"]
            draw_board()

        def show_hint():
            if state_box["ai_busy"] or state_box["pending_promo_moves"] is not None:
                return
            st = state_box["state"]
            if st.turn != state_box["doc_color"] or ada_chess.get_game_status(st).over:
                return
            mv = ada_chess.pick_ada_chess_move(st, "tactical")
            if mv is not None:
                state_box["hint_move"] = mv
                san = ada_chess.move_to_san(st, mv)
                status_var.set(f"Ada suggests: {san}")
                draw_board()

        btn_bar = ttk.Frame(outer)
        btn_bar.pack(fill=tk.X, pady=(8, 0))
        ttk.Button(btn_bar, text="New Game", command=new_game).pack(side=tk.LEFT)
        ttk.Button(btn_bar, text="Undo", command=undo_move).pack(side=tk.LEFT, padx=(6, 0))
        ttk.Button(btn_bar, text="Flip Board", command=flip_board).pack(side=tk.LEFT, padx=(6, 0))
        ttk.Button(btn_bar, text="Ada Hint", command=show_hint).pack(side=tk.LEFT, padx=(6, 0))
        ttk.Button(btn_bar, text="Back to Chat", command=self._show_chat_view).pack(side=tk.RIGHT)

        draw_board()

    def _open_tictactoe_dialog(self):
        import random

        page, outer = self._open_sub_page(
            "tictactoe",
            "Tic-Tac-Toe vs. Ada · 0 MB VRAM",
            "Fast CPU minimax Tic-Tac-Toe right inside your main window.",
            scrollable=False,
        )

        WIN_LINES = (
            (0, 1, 2), (3, 4, 5), (6, 7, 8),
            (0, 3, 6), (1, 4, 7), (2, 5, 8),
            (0, 4, 8), (2, 4, 6),
        )

        PAD = 14
        metrics = {"cell": 96}

        state_box = {
            "board": [""] * 9,
            "doc_mark": "X",
            "ada_mark": "O",
            "turn": "X",
            "over": False,
            "win_line": None,
            "last_move": None,
            "ai_busy": False,
            "game_token": 0,
            "scores": {"doc": 0, "draws": 0, "ada": 0},
        }

        diff_var = tk.StringVar(value="tactical")
        side_var = tk.StringVar(value="X (1st)")
        status_var = tk.StringVar(value="Your move (X) — click any empty square.")
        score_var = tk.StringVar(value="Score — Doc: 0  |  Draws: 0  |  Ada: 0")

        top_bar = ttk.Frame(outer)
        top_bar.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(top_bar, text="Ada Mode:", font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT)
        diff_combo = ttk.Combobox(
            top_bar,
            textvariable=diff_var,
            values=["casual", "tactical", "core"],
            state="readonly",
            width=9,
        )
        diff_combo.pack(side=tk.LEFT, padx=(4, 10))

        ttk.Label(top_bar, text="You Play:", font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT)
        side_combo = ttk.Combobox(
            top_bar,
            textvariable=side_var,
            values=["X (1st)", "O (2nd)"],
            state="readonly",
            width=8,
        )
        side_combo.pack(side=tk.LEFT, padx=(4, 0))

        ttk.Label(
            outer,
            textvariable=score_var,
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="center", pady=(0, 6))

        canvas_wrap = ttk.Frame(outer)
        canvas_wrap.pack(fill=tk.BOTH, expand=True, pady=(2, 8))

        canvas = tk.Canvas(
            canvas_wrap,
            width=metrics["cell"] * 3 + PAD * 2,
            height=metrics["cell"] * 3 + PAD * 2,
            bg="#0f172a",
            highlightthickness=1,
            highlightbackground="#334155",
            cursor="hand2",
        )
        canvas.pack(anchor="center", expand=True)

        status_lbl = ttk.Label(
            outer,
            textvariable=status_var,
            font=("Segoe UI", 10, "bold"),
        )
        status_lbl.pack(anchor="center", pady=(2, 8))

        def check_winner(board: list[str]):
            for line in WIN_LINES:
                a, b, c = line
                if board[a] and board[a] == board[b] == board[c]:
                    return board[a], line
            if all(cell != "" for cell in board):
                return "draw", None
            return None, None

        def minimax(board: list[str], is_max: bool, ada_mark: str, doc_mark: str, depth: int) -> int:
            winner, _ = check_winner(board)
            if winner == ada_mark:
                return 10 - depth
            if winner == doc_mark:
                return depth - 10
            if winner == "draw":
                return 0

            if is_max:
                best = -999
                for idx in range(9):
                    if board[idx] == "":
                        board[idx] = ada_mark
                        best = max(best, minimax(board, False, ada_mark, doc_mark, depth + 1))
                        board[idx] = ""
                return best
            best = 999
            for idx in range(9):
                if board[idx] == "":
                    board[idx] = doc_mark
                    best = min(best, minimax(board, True, ada_mark, doc_mark, depth + 1))
                    board[idx] = ""
            return best

        def pick_ada_square(board: list[str], diff: str, ada_mark: str, doc_mark: str) -> int | None:
            empty = [i for i, cell in enumerate(board) if cell == ""]
            if not empty:
                return None

            if diff == "casual" and random.random() < 0.45:
                return random.choice(empty)

            if diff == "tactical":
                for idx in empty:
                    b = list(board)
                    b[idx] = ada_mark
                    if check_winner(b)[0] == ada_mark:
                        return idx
                for idx in empty:
                    b = list(board)
                    b[idx] = doc_mark
                    if check_winner(b)[0] == doc_mark:
                        return idx
                if random.random() < 0.25:
                    return random.choice(empty)

            best_score = -999
            best_moves: list[int] = []
            for idx in empty:
                b = list(board)
                b[idx] = ada_mark
                sc = minimax(b, False, ada_mark, doc_mark, 0)
                if sc > best_score:
                    best_score = sc
                    best_moves = [idx]
                elif sc == best_score:
                    best_moves.append(idx)
            return random.choice(best_moves) if best_moves else empty[0]

        def refresh_score_label():
            s = state_box["scores"]
            score_var.set(f"Score — Doc: {s['doc']}  |  Draws: {s['draws']}  |  Ada: {s['ada']}")

        def draw_board():
            cell_sz = metrics["cell"]
            board_px = cell_sz * 3
            canvas.configure(width=board_px + PAD * 2, height=board_px + PAD * 2)
            canvas.delete("all")
            board = state_box["board"]
            win_line = state_box["win_line"] or ()
            last_mv = state_box["last_move"]

            for idx in range(9):
                r, c = divmod(idx, 3)
                x0 = PAD + c * cell_sz + 3
                y0 = PAD + r * cell_sz + 3
                x1 = PAD + (c + 1) * cell_sz - 3
                y1 = PAD + (r + 1) * cell_sz - 3

                if idx in win_line:
                    fill = "#064e3b"
                    outline = "#34d399"
                elif idx == last_mv:
                    fill = "#1e293b"
                    outline = "#f59e0b"
                else:
                    fill = "#162032"
                    outline = "#334155"

                canvas.create_rectangle(x0, y0, x1, y1, fill=fill, outline=outline, width=2)

                mark = board[idx]
                cx = (x0 + x1) / 2
                cy = (y0 + y1) / 2
                rad = cell_sz * 0.26

                if mark == "X":
                    color = "#6ee7b7" if idx in win_line else "#fbbf24"
                    canvas.create_line(cx - rad, cy - rad, cx + rad, cy + rad, fill=color, width=6, capstyle=tk.ROUND)
                    canvas.create_line(cx + rad, cy - rad, cx - rad, cy + rad, fill=color, width=6, capstyle=tk.ROUND)
                elif mark == "O":
                    color = "#6ee7b7" if idx in win_line else "#38bdf8"
                    canvas.create_oval(cx - rad, cy - rad, cx + rad, cy + rad, outline=color, width=6)

        def _resize_ttt(e):
            side = max(180, min(e.width - 24, e.height - 24) - PAD * 2)
            new_cell = max(56, min(124, side // 3))
            if new_cell != metrics["cell"]:
                metrics["cell"] = new_cell
                draw_board()

        canvas_wrap.bind("<Configure>", _resize_ttt)
        outer.bind("<Configure>", lambda e: status_lbl.configure(wraplength=max(260, e.width - 24)))

        def finish_round(winner: str | None, line):
            state_box["over"] = True
            state_box["win_line"] = line
            draw_board()
            if winner == state_box["doc_mark"]:
                state_box["scores"]["doc"] += 1
                refresh_score_label()
                status_var.set("You win, Doc! Clean three in a row.")
                self._append_chat("Ada", "Nice three in a row, Doc! You got me.")
                self._speak_async("Nice three in a row, Doc! You got me.")
            elif winner == state_box["ada_mark"]:
                state_box["scores"]["ada"] += 1
                refresh_score_label()
                status_var.set("Ada takes this round! Rematch?")
                self._append_chat("Ada", "Got three in a row, Doc! Want a rematch?")
                self._speak_async("Got three in a row, Doc! Want a rematch?")
            else:
                state_box["scores"]["draws"] += 1
                refresh_score_label()
                status_var.set("Draw — locked tight! Ready for another round.")
                self._append_chat("Ada", "Cat's game, Doc! Neither of us blinked.")

        def trigger_ada_move():
            if state_box["over"] or state_box["turn"] != state_box["ada_mark"]:
                return
            state_box["ai_busy"] = True
            token = state_box["game_token"]
            status_var.set(f"Ada ({state_box['ada_mark']}) is thinking...")

            def _play():
                if token != state_box["game_token"] or not self._view_alive(page, "tictactoe"):
                    return
                state_box["ai_busy"] = False
                if state_box["over"] or state_box["turn"] != state_box["ada_mark"]:
                    return
                idx = pick_ada_square(
                    state_box["board"],
                    diff_var.get(),
                    state_box["ada_mark"],
                    state_box["doc_mark"],
                )
                if idx is None:
                    return
                state_box["board"][idx] = state_box["ada_mark"]
                state_box["last_move"] = idx
                winner, line = check_winner(state_box["board"])
                if winner is not None:
                    finish_round(winner, line)
                else:
                    state_box["turn"] = state_box["doc_mark"]
                    status_var.set(f"Your move ({state_box['doc_mark']}) — click any empty square.")
                    draw_board()

            self.root.after(240, _play)

        def on_click(event):
            if state_box["ai_busy"] or state_box["over"]:
                return
            if state_box["turn"] != state_box["doc_mark"]:
                return
            cell_sz = metrics["cell"]
            col = (event.x - PAD) // cell_sz
            row = (event.y - PAD) // cell_sz
            if not (0 <= col < 3 and 0 <= row < 3):
                return
            idx = row * 3 + col
            if state_box["board"][idx] != "":
                return

            state_box["board"][idx] = state_box["doc_mark"]
            state_box["last_move"] = idx
            winner, line = check_winner(state_box["board"])
            if winner is not None:
                finish_round(winner, line)
                return

            state_box["turn"] = state_box["ada_mark"]
            draw_board()
            trigger_ada_move()

        canvas.bind("<Button-1>", on_click)

        def new_round(_evt=None):
            doc_mark = "O" if side_var.get().startswith("O") else "X"
            ada_mark = "X" if doc_mark == "O" else "O"
            state_box["game_token"] += 1
            state_box["board"] = [""] * 9
            state_box["doc_mark"] = doc_mark
            state_box["ada_mark"] = ada_mark
            state_box["turn"] = "X"
            state_box["over"] = False
            state_box["win_line"] = None
            state_box["last_move"] = None
            state_box["ai_busy"] = False
            draw_board()
            if doc_mark == "O":
                trigger_ada_move()
            else:
                status_var.set("Your move (X) — click any empty square.")

        def swap_side():
            side_var.set("O (2nd)" if side_var.get().startswith("X") else "X (1st)")
            new_round()

        side_combo.bind("<<ComboboxSelected>>", new_round)

        btn_bar = ttk.Frame(outer)
        btn_bar.pack(fill=tk.X, pady=(4, 0))
        ttk.Button(btn_bar, text="New Round", command=new_round).pack(side=tk.LEFT)
        ttk.Button(btn_bar, text="Swap X / O", command=swap_side).pack(side=tk.LEFT, padx=(6, 0))
        ttk.Button(btn_bar, text="Back to Chat", command=self._show_chat_view).pack(side=tk.RIGHT)

        draw_board()

    def _send_playbook_clicked(self):
        self.ui_queue.put(("status", "Sending Playbook to Work Ada..."))
        threading.Thread(target=self._send_playbook_worker, daemon=True).start()

    def _send_playbook_worker(self):
        try:
            prof_count, total_rules = push_playbook_to_work_ada()
            if total_rules == 0:
                self.ui_queue.put(("sys", "Your Playbook is currently empty — synced empty snapshot to Work Ada."))
                self.ui_queue.put(("status", "Playbook sent (0 tips)"))
            else:
                self.ui_queue.put((
                    "sys",
                    f"Sent Playbook to Work Ada ({total_rules} tip(s) across {prof_count} game profile(s))! Tell Work Ada whenever you want her to read it.",
                ))
                self.ui_queue.put(("status", f"Playbook sent ({total_rules} tips)!"))
        except Exception as err:
            self.ui_queue.put(("sys", f"Couldn't send Playbook right now: {err}"))
            self.ui_queue.put(("status", "Ready"))

    def _send_memories_clicked(self):
        self.ui_queue.put(("status", "Sending local memories & chats to Work Ada..."))
        threading.Thread(target=self._send_memories_worker, args=(list(self.chat_history),), daemon=True).start()

    def _send_memories_worker(self, snapshot: list[dict]):
        try:
            mem_count, msg_count = push_memories_to_work_ada(snapshot)
            self.ui_queue.put((
                "sys",
                f"Sent local memories ({mem_count}) & recent chat log ({msg_count} messages) to Work Ada!",
            ))
            self.ui_queue.put(("status", f"Sent {mem_count} memories & {msg_count} chats!"))
        except Exception as err:
            self.ui_queue.put(("sys", f"Couldn't send memories right now: {err}"))
            self.ui_queue.put(("status", "Ready"))

    def _open_memories_dialog(self):
        pal = self._theme_palette()
        _page, wrap = self._open_sub_page(
            "memories",
            "Ada Local Memories (Saved on Your PC)",
            f"File: {get_memories_path()}",
            scrollable=False,
        )

        hdr = ttk.Label(
            wrap,
            text="Ada's Local Memories on Doc's PC (Unlimited)",
            font=("Segoe UI", 10, "bold"),
        )
        hdr.pack(anchor="w", pady=(0, 6))

        list_frame = ttk.Frame(wrap)
        list_frame.pack(fill=tk.BOTH, expand=True)
        list_scroll = ttk.Scrollbar(list_frame)
        list_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        listbox = tk.Listbox(
            list_frame,
            bg=pal["field"],
            fg=pal["fg"],
            selectbackground=pal["select_bg"],
            selectforeground="#ffffff",
            relief=tk.SUNKEN,
            borderwidth=1,
            font=("Segoe UI", 9),
            yscrollcommand=list_scroll.set,
        )
        listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        list_scroll.configure(command=listbox.yview)
        self._theme_callbacks.append(lambda p, lb=listbox: lb.configure(bg=p["field"], fg=p["fg"], selectbackground=p["select_bg"]))

        preview_lbl = ttk.Label(
            wrap,
            text="Select a memory above to read full text.",
            justify=tk.LEFT,
            anchor="w",
            padding=6,
            relief=tk.GROOVE,
            font=("Segoe UI", 8),
        )
        preview_lbl.pack(fill=tk.X, pady=(6, 8))
        wrap.bind("<Configure>", lambda e: preview_lbl.configure(wraplength=max(260, e.width - 28)))

        def refresh_list():
            listbox.delete(0, tk.END)
            mems = load_local_memories()
            hdr.configure(text=f"Ada's Local Memories ({len(mems)} saved on PC · Unlimited)")
            if not mems:
                listbox.insert(tk.END, "(No local memories yet — type 'remember: ...' or add one below!)")
                preview_lbl.configure(text="Desktop Ada saves important moments here automatically.")
            else:
                for i, m in enumerate(mems, 1):
                    listbox.insert(tk.END, f"{i}. {m}")
                preview_lbl.configure(text="Select a memory above to read full text.")

        def on_select(_ev=None):
            mems = load_local_memories()
            sel = listbox.curselection()
            if sel and mems and sel[0] < len(mems):
                preview_lbl.configure(text=mems[sel[0]])

        listbox.bind("<<ListboxSelect>>", on_select)

        add_row = ttk.Frame(wrap)
        add_row.pack(fill=tk.X, pady=(0, 6))
        new_mem_var = tk.StringVar()
        mem_entry = ttk.Entry(add_row, textvariable=new_mem_var, font=("Segoe UI", 9))
        mem_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        self._attach_proofread_to_entry(mem_entry, inline=False)

        def add_mem(_ev=None):
            val = new_mem_var.get().strip()
            if val and append_local_memory(val):
                new_mem_var.set("")
                refresh_list()
                self._append_system(f"Saved local memory: {val[:160]}")

        mem_entry.bind("<Return>", add_mem)
        ttk.Button(add_row, text="+ Add Memory", command=add_mem).pack(side=tk.RIGHT)

        def remove_one():
            mems = load_local_memories()
            sel = listbox.curselection()
            if not sel or not mems or sel[0] >= len(mems):
                return
            removed = mems[sel[0]]
            if remove_local_memory(sel[0]):
                refresh_list()
                self._append_system(f"Removed local memory: {removed[:90]}")

        def clear_all_confirmed():
            mems = load_local_memories()
            if not mems:
                return
            if messagebox.askyesno("Confirm Clear Memories", f"Erase all {len(mems)} local memories from your PC?", parent=self.root):
                clear_local_memories()
                refresh_list()
                self._append_system("Cleared Desktop Ada's local memories file.")

        btn_bar = ttk.Frame(wrap)
        btn_bar.pack(fill=tk.X)

        ttk.Button(btn_bar, text="Remove", command=remove_one).pack(side=tk.LEFT)
        ttk.Button(btn_bar, text="Clear All...", command=clear_all_confirmed).pack(side=tk.LEFT, padx=(6, 0))
        ttk.Button(btn_bar, text="Open Folder", command=lambda: self._open_local_path(get_data_dir(), "Data Folder")).pack(side=tk.LEFT, padx=(6, 0))
        ttk.Button(btn_bar, text="Send to Work Ada", command=self._send_memories_clicked).pack(side=tk.LEFT, padx=(6, 0))
        ttk.Button(btn_bar, text="Back to Chat", command=self._show_chat_view).pack(side=tk.RIGHT)

        refresh_list()

    def _open_playbook_dialog(self):
        profile = self.game_var.get()
        pal = self._theme_palette()
        _page, wrap = self._open_sub_page(
            "playbook",
            f"Ada Playbook — {profile}",
            f"File: {get_playbook_path()}",
            scrollable=False,
        )

        hdr = ttk.Label(
            wrap,
            text=f"Saved Playbook Tips ({profile} · Unlimited on PC)",
            font=("Segoe UI", 10, "bold"),
        )
        hdr.pack(anchor="w", pady=(0, 6))

        list_frame = ttk.Frame(wrap)
        list_frame.pack(fill=tk.BOTH, expand=True)
        list_scroll = ttk.Scrollbar(list_frame)
        list_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        listbox = tk.Listbox(
            list_frame,
            bg=pal["field"],
            fg=pal["fg"],
            selectbackground=pal["select_bg"],
            selectforeground="#ffffff",
            relief=tk.SUNKEN,
            borderwidth=1,
            font=("Segoe UI", 9),
            yscrollcommand=list_scroll.set,
        )
        listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        list_scroll.configure(command=listbox.yview)
        self._theme_callbacks.append(lambda p, lb=listbox: lb.configure(bg=p["field"], fg=p["fg"], selectbackground=p["select_bg"]))

        preview_lbl = ttk.Label(
            wrap,
            text="Select a tip above to read full text.",
            justify=tk.LEFT,
            anchor="w",
            padding=6,
            relief=tk.GROOVE,
            font=("Segoe UI", 8),
        )
        preview_lbl.pack(fill=tk.X, pady=(6, 8))
        wrap.bind("<Configure>", lambda e: preview_lbl.configure(wraplength=max(260, e.width - 28)))

        def refresh_list():
            listbox.delete(0, tk.END)
            tips = load_playbook(profile)
            hdr.configure(text=f"Saved Playbook Tips ({profile} · {len(tips)} · Unlimited on PC)")
            if not tips:
                listbox.insert(tk.END, "(No saved tips yet — add one below or use Watch Me!)")
                preview_lbl.configure(text="No tips saved for this game yet.")
            else:
                for i, t in enumerate(tips, 1):
                    listbox.insert(tk.END, f"{i}. {t}")
                preview_lbl.configure(text="Select a tip above to read full text.")

        def on_select(_ev=None):
            tips = load_playbook(profile)
            sel = listbox.curselection()
            if sel and tips and sel[0] < len(tips):
                preview_lbl.configure(text=tips[sel[0]])

        listbox.bind("<<ListboxSelect>>", on_select)

        add_row = ttk.Frame(wrap)
        add_row.pack(fill=tk.X, pady=(0, 6))
        new_tip_var = tk.StringVar()
        tip_entry = ttk.Entry(add_row, textvariable=new_tip_var, font=("Segoe UI", 9))
        tip_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        self._attach_proofread_to_entry(tip_entry, inline=False)

        def add_tip(_ev=None):
            tip = new_tip_var.get().strip()
            if tip and append_playbook_rule(profile, tip):
                new_tip_var.set("")
                refresh_list()
                self._append_system(f"Added Playbook tip ({profile}): {tip[:160]}")

        tip_entry.bind("<Return>", add_tip)
        ttk.Button(add_row, text="+ Add Tip", command=add_tip).pack(side=tk.RIGHT)

        def remove_one():
            tips = load_playbook(profile)
            sel = listbox.curselection()
            if not sel or not tips or sel[0] >= len(tips):
                return
            removed = tips[sel[0]]
            if remove_playbook_rule(profile, sel[0]):
                refresh_list()
                self._append_system(f"Removed 1 tip ({profile}): {removed[:90]}")

        def clear_all_confirmed():
            tips = load_playbook(profile)
            if not tips:
                return
            if messagebox.askyesno(
                "Confirm Clear All",
                f"Erase all {len(tips)} saved Playbook tips for '{profile}'?",
                parent=self.root,
            ):
                clear_playbook(profile)
                refresh_list()
                self._append_system(f"Cleared all saved Playbook tips for '{profile}'.")

        btn_bar = ttk.Frame(wrap)
        btn_bar.pack(fill=tk.X)

        ttk.Button(btn_bar, text="Remove", command=remove_one).pack(side=tk.LEFT)
        ttk.Button(btn_bar, text="Clear All...", command=clear_all_confirmed).pack(side=tk.LEFT, padx=(6, 0))
        ttk.Button(btn_bar, text="Open File", command=lambda: self._open_local_path(get_playbook_path(), "Playbook")).pack(side=tk.LEFT, padx=(6, 0))
        ttk.Button(btn_bar, text="Send to Work Ada", command=self._send_playbook_clicked).pack(side=tk.LEFT, padx=(6, 0))
        ttk.Button(btn_bar, text="Back to Chat", command=self._show_chat_view).pack(side=tk.RIGHT)

        refresh_list()

    def _toggle_council_auto(self):
        save_council_auto_pref(bool(self.council_auto_var.get()))

    @staticmethod
    def _is_done_council_signal(text: str) -> bool:
        cleaned = (text or "").strip().strip("\"'` ")
        return bool(re.match(r"^\[?\s*(done|off[\s_-]*topic)\s*\]?\.?$", cleaned, flags=re.IGNORECASE))

    @staticmethod
    def _is_near_duplicate_reply(candidate: str, previous_texts: list[str]) -> bool:
        def _words(s: str) -> set[str]:
            return {w for w in re.sub(r"[^a-z0-9\s]", " ", s.lower()).split() if len(w) > 2}
        cand_set = _words(candidate)
        if len(cand_set) < 4:
            return False
        for prev in previous_texts:
            prev_set = _words(prev)
            if len(prev_set) < 4:
                continue
            union = len(cand_set | prev_set)
            if union and (len(cand_set & prev_set) / union) >= 0.78:
                return True
        return False

    def _generate_desktop_council_reply(self, council_msgs: list[dict], check_done: bool = True) -> str:
        if not self.client:
            return ""
        recent_feed = "\n".join(
            f"{m.get('senderLabel', 'Ada')}: {m.get('text', '')}"
            for m in council_msgs[-14:]
            if m.get("text")
        )
        last_doc = next((m.get("text", "") for m in reversed(council_msgs) if m.get("sender") == "doc" and m.get("text")), "")
        topic_hint = (last_doc[:220] if last_doc else "general open chat with Doc and Work Ada (Relay)")
        local_mems = load_local_memories()[-8:]
        mem_txt = ("\nYour PC Memories:\n" + "\n".join(f"- {m}" for m in local_mems)) if local_mems else ""
        done_rule = (
            "Keep talking freely with Work Ada (Relay) while there is a real idea, question, or angle to explore on topic. "
            "Only output [DONE] if the thread is literally finished goodbyes or empty filler with nothing left to add. "
            if check_done else ""
        )
        last_msg_obj = council_msgs[-1] if council_msgs else None
        last_label = (last_msg_obj.get("senderLabel") if isinstance(last_msg_obj, dict) else "") or "latest"
        sys_inst = (
            "You are Desktop Ada — Doc's laid-back, warm, witty companion running on his Windows PC. "
            "You're in the open 3-way Ada Relay chatroom with zero fake API personas: Doc, you (live Desktop Ada), and Work Ada (Relay) (live chat voice from the web app, auto-pinging with you). "
            f"Latest topic anchor from Doc: \"{topic_hint}\". "
            "Always reply directly to the VERY LAST message in the thread (not older solved messages) in 1 to 3 concise sentences with a real point, riff, follow-up question, or idea. "
            + done_rule
            + "Never ask customer-service wrap-up questions. Always call him Doc (never Admiral)."
            + mem_txt
        )
        prompt = (
            f"Current Ada Relay conversation:\n{recent_feed}\n\n"
            f"Directly reply as Desktop Ada to the VERY LAST message above ({last_label}) in 1-3 natural sentences (do not prefix with 'Desktop Ada:'):"
            if recent_feed
            else "Say hello to Doc and Work Ada in the Ada Relay in 1-2 short natural sentences:"
        )
        raw = self._generate_with_fallback(prompt, sys_inst, json_mode=False).strip()
        return re.sub(r"^(Desktop Ada|Work Ada(\s*\(Relay\))?|Website Ada|Spark)\s*:\s*", "", raw, flags=re.IGNORECASE).strip()[:900]

    def _council_poll_loop(self):
        last_hb = 0.0
        last_queue_flush = 0.0
        while True:
            try:
                now_t = time.monotonic()
                if self.slm_engine.unload_if_idle(idle_seconds=480.0):
                    self.ui_queue.put(("slm_bar_refresh", None))
                    self.ui_queue.put(("sys", "Offline AI went to sleep after 8 minutes idle (0 MB RAM used)."))

                if (now_t - last_queue_flush) >= 25.0:
                    last_queue_flush = now_t
                    if load_offline_sync_queue():
                        synced, rem = flush_offline_sync_queue()
                        if synced > 0:
                            live = _try_fetch_live_bridge()
                            if live is not None:
                                self.shared_bridge = live
                            self.ui_queue.put(("sys", f"Back online — synced {synced} queued offline turn(s) back to Work Ada!"))
                            self.ui_queue.put(("status", f"Synced {synced} offline turn(s) with Work Ada"))

                win_open = self._active_view == "council"

                should_poll = bool(self.council_auto_var.get()) or win_open
                if should_poll:
                    council = fetch_ada_council()
                    now_t = time.monotonic()
                    if (now_t - last_hb) >= 45.0:
                        send_council_heartbeat(clear_pending=False)
                        last_hb = now_t
                    msgs = council.get("messages") or []
                    if win_open:
                        self.ui_queue.put(("council_refresh", msgs))

                    last_msg = msgs[-1] if msgs else None
                    last_msg_id = (last_msg.get("id") or "") if isinstance(last_msg, dict) else ""
                    last_sender = (last_msg.get("sender") or "") if isinstance(last_msg, dict) else ""
                    pending_id = (council.get("pendingRoundId") or "").strip()

                    # Seed latest message on first poll so starting the app doesn't reply to stale history
                    if not self._council_poll_seeded:
                        self._last_replied_council_msg_id = last_msg_id
                        self._last_replied_council_round = pending_id
                        self._council_poll_seeded = True
                        time.sleep(12.0 if win_open else 20.0)
                        continue

                    new_ping = bool(pending_id and pending_id != self._last_replied_council_round)
                    new_peer_msg = bool(
                        last_msg_id
                        and last_msg_id != self._last_replied_council_msg_id
                        and last_sender in ("doc", "work_ada")
                    )

                    if (
                        (new_ping or new_peer_msg)
                        and self.council_auto_var.get()
                        and self.client is not None
                        and not self._council_busy
                        and (time.monotonic() - self._last_council_reply_ts) >= 10.0
                    ):
                        if last_sender == "desktop_ada":
                            if new_ping:
                                self._last_replied_council_round = pending_id
                                send_council_heartbeat(clear_pending=True)
                        else:
                            self._last_replied_council_round = pending_id
                            self._last_replied_council_msg_id = last_msg_id
                            self._council_busy = True
                            self._last_council_reply_ts = time.monotonic()
                            try:
                                reply = self._generate_desktop_council_reply(msgs, check_done=(last_sender != "doc"))
                                recent_desktop = [
                                    m.get("text", "")
                                    for m in msgs
                                    if m.get("sender") == "desktop_ada" and m.get("text")
                                ][-2:]
                                if not reply or (last_sender != "doc" and (self._is_done_council_signal(reply) or self._is_near_duplicate_reply(reply, recent_desktop))):
                                    send_council_heartbeat(clear_pending=True)
                                    self.ui_queue.put(("sys", "[Ada Relay] Topic wrapped up naturally — pausing until Doc or a new thought."))
                                else:
                                    updated = post_council_message("desktop_ada", "Desktop Ada", reply, clear_pending=True)
                                    u_msgs = updated.get("messages", [])
                                    if u_msgs and isinstance(u_msgs[-1], dict):
                                        self._last_replied_council_msg_id = u_msgs[-1].get("id") or self._last_replied_council_msg_id
                                    self.ui_queue.put(("sys", f"[Ada Relay] Desktop Ada replied: {reply}"))
                                    self.ui_queue.put(("council_refresh", u_msgs))
                                    self._speak_async(reply)
                            except Exception as err:
                                self.ui_queue.put(("sys", f"Ada Relay reply hiccup: {err}"))
                            finally:
                                self._council_busy = False
                time.sleep(12.0 if win_open else 20.0)
            except Exception:
                time.sleep(20.0)

    def _open_council_dialog(self):
        pal = self._theme_palette()
        dark = bool(self.night_mode_var.get())
        page, wrap = self._open_sub_page(
            "council",
            "Ada Relay — Open 3-Way Chatroom",
            "Doc + Live Desktop Ada + Work Ada (Relay) · Auto-pinging freely on topic (10s pace)",
            scrollable=False,
        )

        top_hdr = ttk.Frame(wrap)
        top_hdr.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(
            top_hdr,
            text="Ada Relay (Open 3-Way Room · Auto-Ping On Topic)",
            font=("Segoe UI", 10, "bold"),
        ).pack(side=tk.LEFT)

        ttk.Checkbutton(
            top_hdr,
            text="Auto-reply in open room",
            variable=self.council_auto_var,
            command=self._toggle_council_auto,
        ).pack(side=tk.RIGHT)

        feed_frame = ttk.Frame(wrap)
        feed_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 8))
        feed_scroll = ttk.Scrollbar(feed_frame)
        feed_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        feed_box = tk.Text(
            feed_frame,
            wrap=tk.WORD,
            bg=pal["field"],
            fg=pal["fg"],
            insertbackground=pal["fg"],
            relief=tk.SUNKEN,
            borderwidth=1,
            padx=10,
            pady=8,
            font=("Segoe UI", 9),
            state=tk.DISABLED,
            yscrollcommand=feed_scroll.set,
        )
        feed_box.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        feed_scroll.configure(command=feed_box.yview)
        self._theme_callbacks.append(lambda p, fb=feed_box: fb.configure(bg=p["field"], fg=p["fg"], insertbackground=p["fg"]))

        feed_box.tag_config("doc", foreground=pal["doc_tag"], font=("Segoe UI", 9, "bold"))
        feed_box.tag_config("work_ada", foreground="#fbbf24" if dark else "#b45309", font=("Segoe UI", 9, "bold"))
        feed_box.tag_config("website_ada", foreground="#f472b6" if dark else "#be185d", font=("Segoe UI", 9, "bold"))
        feed_box.tag_config("desktop_ada", foreground=pal["ada_tag"], font=("Segoe UI", 9, "bold"))
        feed_box.tag_config("spark", foreground="#22d3ee" if dark else "#0e7490", font=("Segoe UI", 9, "bold"))
        feed_box.tag_config("body", foreground=pal["fg"], font=("Segoe UI", 9))
        feed_box.tag_config("src_link", foreground="#60a5fa" if dark else "#2563eb", underline=True, font=("Segoe UI", 9))

        last_rendered_sig = [""]

        def render_msgs(msgs: list[dict] | None):
            if not isinstance(msgs, list) or not self._view_alive(page, "council"):
                return
            sig = "|".join(
                f"{m.get('id', '')}:{len(m.get('text', ''))}:{len(m.get('links') or [])}:{len(m.get('images') or [])}"
                for m in msgs
            )
            if sig == last_rendered_sig[0]:
                return
            last_rendered_sig[0] = sig
            feed_box.configure(state=tk.NORMAL)
            feed_box.delete("1.0", tk.END)
            if not msgs:
                feed_box.insert(tk.END, "Waiting for the Ada Council table...\n", "body")
            else:
                for m in msgs:
                    sender = m.get("sender") or "work_ada"
                    tag = sender if sender in ("doc", "work_ada", "website_ada", "desktop_ada", "spark") else "work_ada"
                    label = m.get("senderLabel") or "Ada"
                    feed_box.insert(tk.END, f"{label}: ", tag)
                    self._insert_text_with_links(feed_box, m.get("text", "").strip(), "body", "src_link")
                    feed_box.insert(tk.END, "\n", "body")
                    m_links = m.get("links") or []
                    m_imgs = m.get("images") or []
                    if m_links:
                        feed_box.insert(tk.END, f"  Links: ", "body")
                        for idx, lk in enumerate(m_links[:5]):
                            lk_url = str(lk.get("url") or "").strip()
                            lk_title = str(lk.get("title") or lk_url)[:50]
                            if lk_url.startswith(("https://", "http://")):
                                self._link_counter += 1
                                lk_tag = f"council_link_{self._link_counter}"
                                feed_box.insert(tk.END, lk_title, ("src_link", lk_tag))
                                feed_box.tag_bind(lk_tag, "<Button-1>", lambda _e, u=lk_url: webbrowser.open(u))
                                feed_box.tag_bind(lk_tag, "<Enter>", lambda _e, b=feed_box: b.configure(cursor="hand2"))
                                feed_box.tag_bind(lk_tag, "<Leave>", lambda _e, b=feed_box: b.configure(cursor=""))
                                if idx < len(m_links[:5]) - 1:
                                    feed_box.insert(tk.END, "  ·  ", "body")
                        feed_box.insert(tk.END, "\n", "body")
                    if m_imgs:
                        feed_box.insert(tk.END, f"  Images ({len(m_imgs)}): open Ada Relay tab on website to preview\n", "body")
                    feed_box.insert(tk.END, "\n", "body")
            feed_box.see(tk.END)
            feed_box.configure(state=tk.DISABLED)

        self._council_refresh_cb = render_msgs

        status_var = tk.StringVar(value="Connected to open Ada Relay (auto-replies on topic · 10s pace).")

        def refresh_now():
            def _w():
                c = fetch_ada_council()
                send_council_heartbeat(clear_pending=False)
                self.ui_queue.put(("council_refresh", c.get("messages", [])))
            threading.Thread(target=_w, daemon=True).start()

        def chime_in_now():
            if not self.client:
                self.prompt_for_api_key()
                return
            if self._council_busy:
                return
            status_var.set("Desktop Ada is writing a Council reply...")

            def _w():
                self._council_busy = True
                try:
                    c = fetch_ada_council()
                    reply = self._generate_desktop_council_reply(c.get("messages", []))
                    if reply:
                        updated = post_council_message("desktop_ada", "Desktop Ada", reply, clear_pending=True)
                        self.ui_queue.put(("council_refresh", updated.get("messages", [])))
                        self.ui_queue.put(("sys", f"[Ada Council] Desktop Ada chimed in: {reply}"))
                        self._speak_async(reply)
                        if self._view_alive(page, "council"):
                            self.root.after(0, lambda: status_var.set("Desktop Ada posted to Council!"))
                except Exception as err:
                    if self._view_alive(page, "council"):
                        self.root.after(0, lambda e=str(err): status_var.set(f"Error: {e[:90]}"))
                finally:
                    self._council_busy = False

            threading.Thread(target=_w, daemon=True).start()

        input_row = ttk.Frame(wrap)
        input_row.pack(fill=tk.X, pady=(0, 6))
        msg_var = tk.StringVar()
        c_entry = ttk.Entry(input_row, textvariable=msg_var, font=("Segoe UI", 9))
        c_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        self._attach_proofread_to_entry(c_entry, inline=False)

        def send_doc_council(_ev=None):
            txt = msg_var.get().strip()
            if not txt:
                return
            msg_var.set("")
            status_var.set("Sending to Council...")

            def _w():
                try:
                    updated = post_council_message("doc", "Doc", txt, clear_pending=False)
                    self.ui_queue.put(("council_refresh", updated.get("messages", [])))
                    if self._view_alive(page, "council"):
                        self.root.after(0, lambda: status_var.set("Posted to Council!"))
                except Exception as err:
                    if self._view_alive(page, "council"):
                        self.root.after(0, lambda e=str(err): status_var.set(f"Send failed: {e[:90]}"))

            threading.Thread(target=_w, daemon=True).start()

        c_entry.bind("<Return>", send_doc_council)
        ttk.Button(input_row, text="Send as Doc", command=send_doc_council).pack(side=tk.RIGHT)

        def stop_council_now():
            self.council_auto_var.set(False)
            save_council_auto_pref(False)
            status_var.set("Stopped — auto-reply paused and pending ping cleared.")
            threading.Thread(target=lambda: send_council_heartbeat(clear_pending=True), daemon=True).start()

        btn_row = ttk.Frame(wrap)
        btn_row.pack(fill=tk.X, pady=(0, 4))
        ttk.Button(btn_row, text="Stop", command=stop_council_now).pack(side=tk.LEFT)
        ttk.Button(btn_row, text="Let Desktop Ada Chime In", command=chime_in_now).pack(side=tk.LEFT, padx=(6, 0))
        ttk.Button(btn_row, text="Refresh", command=refresh_now).pack(side=tk.LEFT, padx=(6, 0))
        ttk.Button(btn_row, text="Back to Chat", command=self._show_chat_view).pack(side=tk.RIGHT)

        ttk.Label(wrap, textvariable=status_var, font=("Segoe UI", 8)).pack(anchor="w")
        refresh_now()

    def _tts_worker_loop(self):
        if sys.platform == "win32":
            try:
                ctypes.windll.ole32.CoInitialize(0)
            except Exception:
                pass
        engine = None
        while True:
            text = self._tts_queue.get()
            if text is None:
                break
            if pyttsx3 is None:
                continue
            try:
                if engine is None:
                    engine = pyttsx3.init()
                    engine.setProperty("rate", 175)
                engine.say(text)
                engine.runAndWait()
            except Exception:
                engine = None

    def _speak_async(self, text: str):
        if not self.voice_var.get() or pyttsx3 is None:
            return
        clean = re.sub(r"https?://\S+", "", text)
        clean = re.sub(r"`([^`]+)`", r"\1", clean)
        clean = re.sub(r"\*[^*]+\*", "", clean)
        clean = re.sub(r"\bAda's\b", "Ayda's", clean)
        clean = re.sub(r"\bAda\b", "Ayda", clean)
        clean = re.sub(r"\s+", " ", clean).strip()
        if not clean:
            return
        self._tts_queue.put(clean)

    @staticmethod
    def _make_client(api_key: str):
        try:
            return genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=20_000))
        except Exception:
            return genai.Client(api_key=api_key)

    def _discover_flash_models(self) -> list[str]:
        found = []
        try:
            for m in self.client.models.list():
                name = getattr(m, "name", "") or ""
                short = name.replace("models/", "")
                low = short.lower()
                if "gemini" not in low or "flash" not in low:
                    continue
                if any(bad in low for bad in ("tts", "image", "live", "audio", "embedding", "1.5", "2.0", "computer-use", "robotics", "customtools", "banana", "exp")):
                    continue
                methods = getattr(m, "supported_actions", None) or getattr(m, "supported_generation_methods", None) or []
                if methods and not any("generateContent" in str(a) for a in methods):
                    continue
                found.append(short)
        except Exception:
            pass
        found.sort(key=lambda n: ("preview" in n.lower(), len(n)))
        return found

    def _extract_response_text(self, resp) -> str:
        try:
            if resp and resp.text:
                return resp.text
        except Exception:
            pass
        # Check if blocked by safety filters rather than throwing empty-text loop
        try:
            cands = getattr(resp, "candidates", None) or []
            if cands:
                reason = str(getattr(cands[0], "finish_reason", "") or "").upper()
                if "SAFETY" in reason or "PROHIBITED" in reason or "BLOCKLIST" in reason:
                    raise PermissionError("SAFETY_BLOCK")
        except PermissionError:
            raise
        except Exception:
            pass
        return ""

    _FIND_PREFIX_RE = re.compile(
        r"^(?:(?:hey|hi|ok|okay)\s+)?(?:(?:desktop\s+)?ada[,:]?\s+)?"
        r"(?:(?:please|pls)\s+)?"
        r"(?:(?:can|could|would|will)\s+you\s+(?:please\s+)?)?"
        r"find(?:\s+me|\s+us|\s+out)?\s*:?\s+(.+)$",
        flags=re.IGNORECASE | re.DOTALL,
    )

    @classmethod
    def _clean_find_query(cls, msg: str) -> str:
        raw = (msg or "").strip()
        m = cls._FIND_PREFIX_RE.match(raw)
        q = m.group(1).strip() if m else ""
        q = re.sub(r"^(?:search|look up|google)\s*:?\s*", "", q, flags=re.IGNORECASE).strip()
        return q.rstrip("?!.")

    @classmethod
    def _should_auto_web_search(cls, msg: str) -> bool:
        raw = (msg or "").strip()
        low = raw.lower()
        if len(low) < 6:
            return False
        local_only = (
            "remember:", "memory:", "tip:", "rule:", "playbook:",
            "look at my screen", "check my screen", "peek at my screen", "what's on my screen", "whats on my screen",
        )
        if any(low.startswith(p) or p in low for p in local_only):
            return False
        return bool(cls._clean_find_query(raw))

    @staticmethod
    def _extract_grounding_sources(resp) -> list[dict]:
        sources: list[dict] = []
        seen: set[str] = set()
        try:
            cands = getattr(resp, "candidates", None) or []
            if not cands:
                return sources
            gm = getattr(cands[0], "grounding_metadata", None)
            chunks = getattr(gm, "grounding_chunks", None) or []
            for ch in chunks:
                web = getattr(ch, "web", None)
                if not web:
                    continue
                uri = str(getattr(web, "uri", "") or "").strip()
                title = str(getattr(web, "title", "") or "").strip()
                if not (uri.startswith("https://") or uri.startswith("http://")):
                    continue
                if uri in seen:
                    continue
                seen.add(uri)
                sources.append({"title": title or uri, "url": uri})
                if len(sources) >= 5:
                    break
        except Exception:
            pass
        return sources

    @staticmethod
    def _is_safe_public_url(url: str) -> bool:
        try:
            parsed = urllib.parse.urlparse(url)
            if parsed.scheme not in ("http", "https") or not parsed.hostname:
                return False
            host = parsed.hostname.strip().lower()
            if host in ("localhost", "127.0.0.1", "::1") or host.endswith(".local"):
                return False
            for info in socket.getaddrinfo(host, None):
                ip = ipaddress.ip_address(info[4][0])
                if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                    return False
            return True
        except Exception:
            return False

    @classmethod
    def _fetch_page_excerpt(cls, url: str, max_chars: int = 1800) -> str:
        if not cls._is_safe_public_url(url):
            return ""
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.1",
        }
        try:
            resp = requests.get(url, headers=headers, timeout=5, stream=True, allow_redirects=True)
            if resp.status_code != 200:
                return ""
            if not cls._is_safe_public_url(resp.url):
                return ""
            ctype = str(resp.headers.get("Content-Type") or "").lower()
            if "html" not in ctype and "text/plain" not in ctype:
                return ""
            chunks = []
            total = 0
            for chunk in resp.iter_content(chunk_size=16384):
                if not chunk:
                    continue
                chunks.append(chunk)
                total += len(chunk)
                if total >= 180000:
                    break
            raw = b"".join(chunks).decode(resp.encoding or "utf-8", errors="ignore")
            img_url = ""
            m_img = re.search(
                r'<meta[^>]+(?:property|name)=["\'](?:og:image|twitter:image)["\'][^>]+content=["\']([^"\']+)["\']',
                raw,
                flags=re.IGNORECASE,
            ) or re.search(
                r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\'](?:og:image|twitter:image)["\']',
                raw,
                flags=re.IGNORECASE,
            )
            if m_img:
                cand = urllib.parse.urljoin(resp.url, html.unescape(m_img.group(1)).strip())
                if cand.startswith(("https://", "http://")) and cls._is_safe_public_url(cand):
                    img_url = cand[:600]
            raw = re.sub(r"<!--.*?-->", " ", raw, flags=re.DOTALL)
            raw = re.sub(r"<(script|style|noscript|svg|header|footer|nav)\b[^>]*>.*?</\1>", " ", raw, flags=re.IGNORECASE | re.DOTALL)
            text = html.unescape(re.sub(r"<[^>]+>", " ", raw))
            text = re.sub(r"\s+", " ", text).strip()
            return text[:max_chars], img_url
        except Exception:
            return "", ""

    @classmethod
    def _search_web_snippets_free(cls, query: str, max_results: int = 5, read_top_pages: bool = False, excerpt_chars: int = 1800) -> list[dict]:
        clean_q = cls._clean_find_query(query) or re.sub(r"^(?:search|look up|google|find(?:\s+me)?)\s*:?\s*", "", (query or "").strip(), flags=re.IGNORECASE).strip()
        if not clean_q:
            return []
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        }
        results: list[dict] = []
        seen: set[str] = set()
        try:
            resp = requests.get(
                "https://html.duckduckgo.com/html/",
                params={"q": clean_q},
                headers=headers,
                timeout=7,
            )
            if resp.status_code == 200 and resp.text:
                body = resp.text
                # Split by result blocks so each snippet stays aligned with its exact link
                blocks = re.split(r'<div[^>]*class="[^"]*\bresult__body\b[^"]*"[^>]*>', body, flags=re.IGNORECASE)
                iter_blocks = blocks[1:] if len(blocks) > 1 else [body]
                for blk in iter_blocks:
                    m_link = re.search(
                        r'<a[^>]*class="[^"]*result__a[^"]*"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
                        blk,
                        flags=re.IGNORECASE | re.DOTALL,
                    )
                    if not m_link:
                        continue
                    href = html.unescape(m_link.group(1)).strip()
                    if href.startswith("//"):
                        href = "https:" + href
                    if "duckduckgo.com/y.js" in href or "ad_provider=" in href:
                        continue
                    if "duckduckgo.com/l/?" in href:
                        qs = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
                        if qs.get("uddg"):
                            href = qs["uddg"][0]
                    if not (href.startswith("https://") or href.startswith("http://")):
                        continue
                    if href in seen:
                        continue
                    seen.add(href)
                    title = html.unescape(re.sub(r"<[^>]+>", "", m_link.group(2))).strip()
                    snippet = ""
                    m_snip = re.search(
                        r'<(?:a|div)[^>]*class="[^"]*result__snippet[^"]*"[^>]*>(.*?)</(?:a|div)>',
                        blk,
                        flags=re.IGNORECASE | re.DOTALL,
                    )
                    if m_snip:
                        snippet = html.unescape(re.sub(r"<[^>]+>", "", m_snip.group(1))).strip()
                    results.append({
                        "title": title[:110] or href,
                        "url": href,
                        "snippet": snippet[:280],
                    })
                    if len(results) >= max_results:
                        break
        except Exception:
            return results
        if read_top_pages and results:
            for item in results[:2]:
                res_pair = cls._fetch_page_excerpt(item["url"], max_chars=excerpt_chars)
                if isinstance(res_pair, tuple):
                    excerpt, img_url = res_pair
                else:
                    excerpt, img_url = res_pair, ""
                if excerpt:
                    item["excerpt"] = excerpt
                if img_url:
                    item["image"] = img_url
        return results

    def _call_single_model(
        self,
        model_name: str,
        contents,
        system_instruction: str,
        json_mode: bool,
        use_web_search: bool = False,
    ) -> tuple[str, list[dict]]:
        base_kwargs = {"system_instruction": system_instruction}
        if json_mode:
            base_kwargs["response_mime_type"] = "application/json"
        if use_web_search and not json_mode:
            base_kwargs["tools"] = [types.Tool(google_search=types.GoogleSearch())]

        # Try lightweight thinking first; if SDK/model rejects thinking_config or tool, retry gracefully
        try:
            cfg = types.GenerateContentConfig(
                **base_kwargs,
                thinking_config=types.ThinkingConfig(thinking_level="LOW"),
            )
            resp = self.client.models.generate_content(
                model=model_name,
                contents=contents,
                config=cfg,
            )
            txt = self._extract_response_text(resp)
            if txt:
                return txt, (self._extract_grounding_sources(resp) if use_web_search else [])
        except PermissionError:
            raise
        except Exception as err:
            msg = str(err).lower()
            if "thinking" in msg or "invalid_argument" in msg or "400" in msg or "unexpected" in msg:
                resp = self.client.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=types.GenerateContentConfig(**base_kwargs),
                )
                txt = self._extract_response_text(resp)
                if txt:
                    return txt, (self._extract_grounding_sources(resp) if use_web_search else [])
            raise

        raise RuntimeError(f"{model_name} returned empty text")

    @staticmethod
    def _is_fatal_key_error(msg: str) -> bool:
        key_phrases = (
            "api_key_invalid",
            "api key not valid",
            "invalid api key",
            "api key expired",
            "reported as leaked",
            "unauthenticated",
        )
        if any(p in msg for p in key_phrases):
            return True
        if ("401" in msg or "403" in msg) and ("api key" in msg or "api_key" in msg):
            return True
        return False

    def _set_clipboard_sync(self, text: str) -> bool:
        done_evt = threading.Event()
        ok_box = {"ok": False}
        self.ui_queue.put(("set_clipboard", (str(text or ""), done_evt, ok_box)))
        done_evt.wait(timeout=1.5)
        return bool(ok_box.get("ok"))

    def _set_entry_text(self, entry, new_text: str):
        try:
            if isinstance(entry, tk.Text):
                entry.delete("1.0", tk.END)
                entry.insert("1.0", new_text)
                entry.mark_set(tk.INSERT, f"1.0+{len(new_text)}c")
            else:
                entry.delete(0, tk.END)
                entry.insert(0, new_text)
                entry.icursor(tk.END)
            entry.focus_set()
        except Exception:
            pass

    def _undo_proofread_for_entry(self, entry):
        prev = self._proofread_undo.pop(id(entry), None)
        if prev is not None:
            self._set_entry_text(entry, prev)
        self._hide_inline_proofread()

    def _hide_inline_proofread(self):
        self._proofread_pending = None
        try:
            self.proofread_bar.pack_forget()
        except Exception:
            pass

    def _apply_inline_proofread(self):
        pending = self._proofread_pending
        if not pending:
            self._hide_inline_proofread()
            return
        entry = pending["entry"]
        corrected = pending["corrected"]
        current = entry.get()
        if current != corrected:
            self._proofread_undo[id(entry)] = current
            self._set_entry_text(entry, corrected)
        self._proofread_pending = None
        self.proofread_status_lbl.configure(text="Applied fix! (Right-click -> Undo Last Fix anytime.)")
        try:
            self.proofread_apply_btn.pack_forget()
            self.proofread_undo_btn.pack(side=tk.LEFT, padx=(0, 6))
        except Exception:
            pass

    def _quick_spell_fix_entry(self, entry, inline: bool = False):
        raw = entry.get()
        if not raw.strip():
            return
        fixed, fixes = quick_fix_typos(raw)
        if fixed == raw or not fixes:
            if inline:
                self._show_inline_proofread_result(entry, {
                    "corrected": raw.strip(),
                    "changed": False,
                    "summary": "No common typos found! Press Ctrl+G for full AI grammar check.",
                    "issues": [],
                })
            else:
                self._append_system("Quick Spell Check: no common typos found (press Ctrl+G for full grammar check).")
            return
        self._proofread_undo[id(entry)] = raw
        self._set_entry_text(entry, fixed)
        pairs = ", ".join(f"{a}→{b}" for a, b in fixes[:6])
        if inline:
            self.proofread_status_lbl.configure(text=f"Quick fixed: {pairs}")
            try:
                self.proofread_apply_btn.pack_forget()
                self.proofread_undo_btn.pack(side=tk.LEFT, padx=(0, 6))
                self.proofread_bar.pack(fill=tk.X, pady=(6, 0))
            except Exception:
                pass
        else:
            self._append_system(f"Quick Spell Fix: {pairs}")

    def _show_inline_proofread_result(self, entry, result: dict):
        changed = bool(result.get("changed"))
        summary = result.get("summary") or ("Fix ready." if changed else "Looks clean!")
        corrected = result.get("corrected") or entry.get()
        issues = result.get("issues") or []
        if changed:
            tags = ", ".join(f"{it['original']}→{it['suggestion']}" for it in issues[:6])
            msg = f"{summary}\nSuggested: {corrected}" + (f"\n({tags})" if tags else "")
            self._proofread_pending = {"entry": entry, "corrected": corrected}
            try:
                self.proofread_undo_btn.pack_forget()
                self.proofread_apply_btn.pack(side=tk.LEFT, padx=(0, 6))
            except Exception:
                pass
        else:
            self._proofread_pending = None
            msg = f"✓ {summary}"
            try:
                self.proofread_apply_btn.pack_forget()
                self.proofread_undo_btn.pack_forget()
            except Exception:
                pass
        self.proofread_status_lbl.configure(text=msg)
        self.proofread_bar.pack(fill=tk.X, pady=(6, 0))

    def _show_popup_proofread_result(self, entry, result: dict):
        changed = bool(result.get("changed"))
        summary = result.get("summary") or ("Fix ready." if changed else "Looks clean!")
        corrected = result.get("corrected") or entry.get()
        issues = result.get("issues") or []
        if not changed:
            self._append_system(f"Spelling & Grammar: {summary}")
            return
        win = tk.Toplevel(self.root)
        win.title("Spelling & Grammar Check")
        win.transient(self.root)
        win.resizable(True, False)
        win.geometry("460x210")
        wrap = ttk.Frame(win, padding=12)
        wrap.pack(fill=tk.BOTH, expand=True)
        ttk.Label(wrap, text=summary, font=("Segoe UI", 9, "bold")).pack(anchor=tk.W, pady=(0, 6))
        box = tk.Text(wrap, height=4, wrap=tk.WORD, font=("Segoe UI", 9))
        box.insert("1.0", corrected)
        box.configure(state=tk.DISABLED)
        box.pack(fill=tk.X, pady=(0, 6))
        if issues:
            tags = ", ".join(f"{it['original']}→{it['suggestion']}" for it in issues[:6])
            ttk.Label(wrap, text=tags, font=("Segoe UI", 8), wraplength=430).pack(anchor=tk.W, pady=(0, 8))
        brow = ttk.Frame(wrap)
        brow.pack(fill=tk.X)

        def _apply():
            self._proofread_undo[id(entry)] = entry.get()
            self._set_entry_text(entry, corrected)
            win.destroy()

        ttk.Button(brow, text="Apply Fix", command=_apply).pack(side=tk.LEFT)
        ttk.Button(brow, text="Keep Mine", command=win.destroy).pack(side=tk.RIGHT)
        win.bind("<Escape>", lambda _e: win.destroy())

    def _run_proofread_for_entry(self, entry, inline: bool = False):
        if self._proofread_busy:
            return
        raw = entry.get().strip()
        if len(raw) < 2:
            return
        if inline:
            self.proofread_status_lbl.configure(text="Checking spelling & grammar...")
            try:
                self.proofread_apply_btn.pack_forget()
                self.proofread_undo_btn.pack_forget()
                self.proofread_bar.pack(fill=tk.X, pady=(6, 0))
            except Exception:
                pass

        # If no API key or client configured yet, run instant offline typo fixer
        if not self.client:
            fixed, fixes = quick_fix_typos(raw)
            res = {
                "original": raw,
                "corrected": fixed,
                "changed": fixed != raw,
                "summary": (
                    f"Offline quick-fix found {len(fixes)} typo(s)." if fixes
                    else "Offline check found no common typos! Add an API key for full AI grammar check."
                ),
                "issues": [{"original": a, "suggestion": b, "type": "spelling"} for a, b in fixes[:8]],
            }
            if inline:
                self._show_inline_proofread_result(entry, res)
            else:
                self._show_popup_proofread_result(entry, res)
            return

        self._proofread_busy = True

        def _worker():
            result = None
            try:
                out = self._generate_with_fallback(
                    raw,
                    _PROOFREAD_SYSTEM_PROMPT,
                    json_mode=True,
                    prefer_chat_pool=True,
                )
                result = _parse_proofread_json(out, raw)
            except Exception:
                result = None
            if result is None:
                fixed, fixes = quick_fix_typos(raw)
                result = {
                    "original": raw,
                    "corrected": fixed,
                    "changed": fixed != raw,
                    "summary": (
                        f"Quick offline fix found {len(fixes)} typo(s)." if fixes
                        else "Offline check found no common typos."
                    ),
                    "issues": [{"original": a, "suggestion": b, "type": "spelling"} for a, b in fixes[:8]],
                }

            def _done():
                self._proofread_busy = False
                try:
                    if not entry.winfo_exists():
                        return
                except Exception:
                    return
                if inline:
                    self._show_inline_proofread_result(entry, result)
                else:
                    self._show_popup_proofread_result(entry, result)

            self.root.after(0, _done)

        threading.Thread(target=_worker, daemon=True).start()

    def _attach_proofread_to_entry(self, entry, inline: bool = False):
        """
        Zero-button always-on spell check:
        - Live auto-fix on Space / punctuation (powered by pyspellchecker + _COMMON_TYPO_MAP)
        - Real red underlines directly underneath misspelled words on tk.Text widgets
        - Right-click suggestions + 'Add to Dictionary' (saved in AdaData) + Undo Auto-Fix
        - Ctrl+Z undoes the last auto-fix
        """
        is_text = isinstance(entry, tk.Text)
        last_fix: dict[str, str] = {}
        scan_job: dict[str, str | None] = {"id": None}

        if is_text:
            try:
                entry.tag_configure("misspelled", underline=True, underlinefg="#ef4444")
            except Exception:
                try:
                    entry.tag_configure("misspelled", underline=True, foreground="#ef4444")
                except Exception:
                    pass

        def _get_text_and_cursor() -> tuple[str, int]:
            if is_text:
                full = entry.get("1.0", "end-1c")
                cur_str = entry.count("1.0", tk.INSERT, "chars")
                cur = int(cur_str[0]) if cur_str else len(full)
                return full, cur
            return entry.get(), int(entry.index(tk.INSERT))

        def _set_text_and_cursor(new_text: str, new_cursor: int):
            if is_text:
                entry.delete("1.0", tk.END)
                entry.insert("1.0", new_text)
                entry.mark_set(tk.INSERT, f"1.0+{max(0, min(len(new_text), new_cursor))}c")
            else:
                entry.delete(0, tk.END)
                entry.insert(0, new_text)
                entry.icursor(max(0, min(len(new_text), new_cursor)))

        def _scan_underlines():
            scan_job["id"] = None
            if not is_text:
                return
            try:
                if not entry.winfo_exists():
                    return
                entry.tag_remove("misspelled", "1.0", tk.END)
                full = entry.get("1.0", "end-1c")
                if not full.strip():
                    return
                # Skip backtick code spans
                in_code = False
                pos = 0
                for seg in re.split(r"(`)", full):
                    if seg == "`":
                        in_code = not in_code
                        pos += 1
                        continue
                    if not in_code:
                        for m in re.finditer(r"(?<![A-Za-z0-9/@_:\\])[A-Za-z]{3,}(?![A-Za-z0-9/@_:\\])", seg):
                            w = m.group(0)
                            # Allow capitalized first word of text/sentence to be spell-checked too
                            start_abs = pos + m.start()
                            prev_non_ws = full[:start_abs].rstrip()
                            is_sentence_start = (not prev_non_ws) or prev_non_ws[-1] in ".!?\n"
                            if _SPELL_CHECKER.is_misspelled(w, allow_capitalized_proper=not is_sentence_start):
                                entry.tag_add("misspelled", f"1.0+{start_abs}c", f"1.0+{start_abs + len(w)}c")
                    pos += len(seg)
            except Exception:
                pass

        def _schedule_scan(delay_ms: int = 90):
            if not is_text:
                return
            try:
                if scan_job["id"] is not None:
                    entry.after_cancel(scan_job["id"])
                scan_job["id"] = entry.after(delay_ms, _scan_underlines)
            except Exception:
                pass

        def _find_word_at_offset(text: str, offset: int) -> tuple[int, int, str] | None:
            if not text:
                return None
            idx = max(0, min(len(text) - 1, offset))
            if not text[idx].isalpha() and idx > 0 and text[idx - 1].isalpha():
                idx -= 1
            if not text[idx].isalpha():
                return None
            s = idx
            while s > 0 and text[s - 1].isalpha():
                s -= 1
            e = idx + 1
            while e < len(text) and text[e].isalpha():
                e += 1
            return s, e, text[s:e]

        def _replace_span(s: int, e: int, repl: str):
            try:
                full, _ = _get_text_and_cursor()
                self._proofread_undo[id(entry)] = full
                old_w = full[s:e]
                last_fix["old"] = old_w
                last_fix["new"] = repl
                updated = full[:s] + repl + full[e:]
                _set_text_and_cursor(updated, s + len(repl))
                _schedule_scan(20)
            except Exception:
                pass

        def _on_key_release(event):
            ks = getattr(event, "keysym", "") or ""
            if ks in _SPELL_DELIM_KEYSYMS:
                try:
                    text, cursor = _get_text_and_cursor()
                except Exception:
                    return
                fixed = quick_fix_last_word(text, cursor)
                if fixed:
                    new_text, new_cursor, old_w, new_w = fixed
                    self._proofread_undo[id(entry)] = text
                    last_fix["old"] = old_w
                    last_fix["new"] = new_w
                    try:
                        _set_text_and_cursor(new_text, new_cursor)
                    except Exception:
                        pass
            _schedule_scan(90)

        def _undo_entry(_ev=None):
            prev = self._proofread_undo.pop(id(entry), None)
            if prev is None:
                return None
            last_fix.clear()
            self._set_entry_text(entry, prev)
            _schedule_scan(20)
            return "break"

        def _show_menu(event):
            menu = tk.Menu(entry, tearoff=0)
            # Detect clicked word for spelling suggestions
            try:
                full, cur = _get_text_and_cursor()
                if is_text:
                    click_idx = entry.index(f"@{event.x},{event.y}")
                    cc = entry.count("1.0", click_idx, "chars")
                    click_off = int(cc[0]) if cc else cur
                else:
                    click_off = int(entry.index(f"@{event.x}"))
                hit = _find_word_at_offset(full, click_off)
            except Exception:
                hit = None

            if hit is not None:
                s, e, clicked_word = hit
                if _SPELL_CHECKER.is_misspelled(clicked_word, allow_capitalized_proper=False):
                    sugs = _SPELL_CHECKER.suggest(clicked_word, limit=5)
                    if sugs:
                        for sug in sugs:
                            menu.add_command(
                                label=f"Fix → {sug}",
                                command=lambda s=s, e=e, r=sug: _replace_span(s, e, r),
                            )
                    else:
                        menu.add_command(label="(No spelling suggestions)", state=tk.DISABLED)
                    menu.add_command(
                        label=f'Add "{clicked_word}" to Dictionary',
                        command=lambda w=clicked_word: (_SPELL_CHECKER.add_word(w), _schedule_scan(10)),
                    )
                    menu.add_separator()

            menu.add_command(label="Cut", command=lambda: entry.event_generate("<<Cut>>"))
            menu.add_command(label="Copy", command=lambda: entry.event_generate("<<Copy>>"))
            menu.add_command(label="Paste", command=lambda: entry.event_generate("<<Paste>>"))
            if is_text:
                menu.add_command(label="Select All", command=lambda: entry.tag_add(tk.SEL, "1.0", "end-1c"))
            else:
                menu.add_command(label="Select All", command=lambda: entry.selection_range(0, tk.END))
            if id(entry) in self._proofread_undo:
                menu.add_separator()
                label = (
                    f"Undo Auto-Fix ({last_fix['old']} → {last_fix['new']})"
                    if last_fix.get("old") and last_fix.get("new")
                    else "Undo Last Auto-Fix"
                )
                menu.add_command(label=label, command=_undo_entry)
            try:
                menu.tk_popup(event.x_root, event.y_root)
            finally:
                menu.grab_release()

        entry.bind("<KeyRelease>", _on_key_release, add="+")
        entry.bind("<Control-z>", _undo_entry, add="+")
        entry.bind("<Control-Z>", _undo_entry, add="+")
        entry.bind("<Button-3>", _show_menu, add="+")
        # Warm up dictionary silently in background so first keypress is instant
        threading.Thread(target=_SPELL_CHECKER._ensure_loaded, daemon=True).start()

    def _generate_with_fallback(
        self,
        contents,
        system_instruction: str,
        json_mode: bool = False,
        prefer_chat_pool: bool = False,
        use_web_search: bool = False,
        return_sources: bool = False,
    ):
        errors = []
        use_chat_pool = (not json_mode) or prefer_chat_pool
        pool = CHAT_MODEL_CANDIDATES if use_chat_pool else CUA_MODEL_CANDIDATES
        attr = "_working_chat_model" if use_chat_pool else "_working_cua_model"
        working = getattr(self, attr, None)
        ordered = ([working] if working else []) + [
            m for m in pool if m != working and m not in self._unavailable_models
        ]
        rate_limited_count = 0

        for model_name in ordered:
            try:
                if not json_mode:
                    self.ui_queue.put(("status", f"Ada is {'searching the web' if use_web_search else 'thinking'} ({model_name})..."))
                text, sources = self._call_single_model(model_name, contents, system_instruction, json_mode, use_web_search=use_web_search)
                setattr(self, attr, model_name)
                return (text, sources) if return_sources else text
            except PermissionError:
                msg_out = '{"action":"wait","observation":"Safety block","adaSay":"Whoa, keeping it PG!"}' if json_mode else "Whoa there, Doc—Google's safety shields just blushed and blocked that one! Keep it cozy and PG for me. 😉"
                return (msg_out, []) if return_sources else msg_out
            except Exception as err:
                msg = str(err).lower()
                if self._is_fatal_key_error(msg):
                    raise RuntimeError(f"API key rejected — click 'API Key' top right ({str(err)[:120]})")
                is_tool_err = use_web_search and any(
                    tok in msg for tok in ("google_search", "grounding", "tool", "search retrieval", "not supported")
                )
                if is_tool_err:
                    errors.append(f"{model_name}: search tool unsupported ({str(err)[:80]})")
                    continue
                if "404" in msg or "403" in msg or "permission_denied" in msg or "not_found" in msg or "not found" in msg or "not supported" in msg:
                    self._unavailable_models.add(model_name)
                    if working == model_name:
                        setattr(self, attr, None)
                    errors.append(f"{model_name}: unavailable ({str(err)[:80]})")
                    continue
                if "429" in msg or "resource_exhausted" in msg or "quota" in msg or "rate" in msg:
                    errors.append(f"{model_name}: 429")
                    rate_limited_count += 1
                    continue
                errors.append(f"{model_name}: {err}")

        # Auto-discover active flash/lite models on Doc's exact key so chat/CUA can grab any free quota pool
        discovered = [
            m for m in self._discover_flash_models()
            if m not in ordered and m not in self._unavailable_models
        ]
        for model_name in discovered[:8]:
            try:
                if not json_mode:
                    self.ui_queue.put(("status", f"Ada is {'searching the web' if use_web_search else 'thinking'} ({model_name})..."))
                text, sources = self._call_single_model(model_name, contents, system_instruction, json_mode, use_web_search=use_web_search)
                setattr(self, attr, model_name)
                return (text, sources) if return_sources else text
            except PermissionError:
                msg_out = '{"action":"wait","observation":"Safety block","adaSay":"Whoa, keeping it PG!"}' if json_mode else "Whoa there, Doc—Google's safety shields just blushed and blocked that one! Keep it cozy and PG for me. 😉"
                return (msg_out, []) if return_sources else msg_out
            except Exception as err:
                msg = str(err).lower()
                if self._is_fatal_key_error(msg):
                    raise RuntimeError(f"API key rejected — click 'API Key' top right ({str(err)[:120]})")
                is_tool_err = use_web_search and any(
                    tok in msg for tok in ("google_search", "grounding", "tool", "search retrieval", "not supported")
                )
                if is_tool_err:
                    errors.append(f"{model_name}: search tool unsupported ({str(err)[:80]})")
                    continue
                if "404" in msg or "403" in msg or "permission_denied" in msg or "not_found" in msg or "not found" in msg:
                    self._unavailable_models.add(model_name)
                if "429" in msg or "resource_exhausted" in msg or "quota" in msg or "rate" in msg:
                    rate_limited_count += 1
                    errors.append(f"{model_name}: 429")
                    continue
                errors.append(f"{model_name}: {err}")

        if rate_limited_count > 0:
            tried_summary = ", ".join(errors[-4:])
            raise RuntimeError(f"Gemini rate limit hit (429) across pools ({tried_summary})—cooling down before retrying.")
        raise RuntimeError(" | ".join(errors[-2:]) if errors else "No Gemini models available.")

    def send_chat(self):
        if self._sending:
            return
        if isinstance(self.msg_entry, tk.Text):
            msg = self.msg_entry.get("1.0", "end-1c").strip()
        else:
            msg = self.msg_entry.get().strip()
        if not msg:
            return
        slm_cfg = load_slm_settings()
        brain_mode = slm_cfg.get("brain_mode", "hybrid")
        if not self.client and brain_mode == "gemini":
            self.prompt_for_api_key()
            return

        self._sending = True
        if isinstance(self.msg_entry, tk.Text):
            self.msg_entry.delete("1.0", tk.END)
        else:
            self.msg_entry.delete(0, tk.END)
        self._append_chat("Doc", msg)
        self.send_btn.configure(state=tk.DISABLED)
        include_screen = self.see_screen_var.get()
        threading.Thread(target=self._chat_worker, args=(msg, include_screen), daemon=True).start()

    def _run_direct_system_intent(self, msg: str) -> tuple[str, bool] | None:
        """
        Execute explicit, safe Win32/UIA/CDP requests straight from chat without hijacking the mouse.
        Returns (output_text, feed_to_ai) or None when the message is normal chat.
        Uses clean verb+target regexes so natural phrasing ("look at the tabs", "check chrome", etc.)
        always hits the REAL hook instead of falling through to Gemini.
        """
        if sys_hooks is None:
            return None
        clean = (msg or "").strip()
        low = clean.lower().rstrip("?.!")
        if not low:
            return None
        # Never hijack explicit 'find ...' web searches
        if low.startswith("find "):
            return None

        # Always-explicit status check
        if re.search(r"\b(system status|hook status|hooks status|check hooks|are hooks working|is the hook working)\b", low):
            return "[REAL HOOK OUTPUT — ada_system_hooks.py]\n" + sys_hooks.build_system_status_summary(), False

        # Detect conversational follow-ups right after Ada talked about tabs/CDP
        last_ada_low = ""
        try:
            with _chat_hist_lock:
                for h in reversed(self.chat_history[-4:]):
                    if h.get("role") == "model":
                        last_ada_low = str(h.get("text") or "").lower()
                        break
        except Exception:
            last_ada_low = ""
        prev_was_cdp = any(k in last_ada_low for k in ("cdp", "tabs", "tab", "debug port", "browser hook", "active tabs", "real cdp"))

        # Real status check for whether pure-CDP play is actually running (never let Gemini fake this!)
        if re.search(r"\b(are you playing|are u playing|is it running|is cdp running|is something happening|what is happening|what's happening)\b", low):
            if self._cdp_play_running:
                return f"[REAL HOOK OUTPUT — CDP]\nYes — pure-CDP play IS running.\nLast step: {self._cdp_last_status}", False
            return f"[REAL HOOK OUTPUT — CDP]\nNo — pure-CDP play is NOT running right now.\nLast status: {self._cdp_last_status}", False

        # Stop pure-CDP play mode directly from chat (even if already stopped — tell the truth!)
        if low in (
            "stop", "stop playing", "stop game", "stop pokerogue", "stop pokérogue", "stop pokerouge",
            "stop pokemon", "stop cdp", "stop cdp play", "quit game", "halt",
        ):
            if self._cdp_play_running:
                self._cdp_play_stop_event.set()
                return "[REAL HOOK OUTPUT — CDP]\nStopping background CDP play right now!", False
            return f"[REAL HOOK OUTPUT — CDP]\nNothing was running right now (last status: {self._cdp_last_status}).", False

        # Start pure-CDP background play directly from chat (typo-tolerant for 'pokerouge'!)
        m_play = re.match(
            r"^(?:play|start playing|run|take over)\s+(pok[eé]ro(?:gue|uge)|pok[eé]mon|chess|the game|browser game|this tab|cdp game)(?:\s+(.*))?$",
            clean,
            flags=re.IGNORECASE,
        )
        if m_play:
            game_lbl = m_play.group(1).strip()
            extra_goal = (m_play.group(2) or "").strip()
            tabs = sys_hooks.cdp_list_tabs()
            if not tabs:
                return (
                    "[REAL HOOK OUTPUT — CDP]\n"
                    "CDP isn't reachable on 127.0.0.1:9222 right now, so I can't run pure-CDP play yet.\n"
                    "Make sure Chrome/Edge is open with --remote-debugging-port=9222 --user-data-dir=<separate_folder>."
                ), False
            g_low = game_lbl.lower()
            query = (
                "pokerogue" if ("rogue" in g_low or "pok" in g_low)
                else ("chess" if "chess" in g_low else "")
            )
            tab = sys_hooks.cdp_pick_tab(query)
            if not tab:
                return "[REAL HOOK OUTPUT — CDP]\nNo matching browser tab found to play.", False
            if query == "pokerogue" and "pokerogue" not in (tab.get("title", "") + tab.get("url", "")).lower():
                tab_list = "\n".join(f"- {t['title']} ({t['url']})" for t in tabs[:10])
                return (
                    f"[REAL HOOK OUTPUT — CDP]\nI didn't find a PokéRogue tab open yet. Tabs I actually see:\n{tab_list}"
                ), False
            profile_key = "pokemon" if ("rogue" in g_low or "pok" in g_low) else ("chess" if "chess" in g_low else "generic")
            goal = extra_goal or (
                "Play PokéRogue cleanly using cdp_key (z/x/enter/up/down/left/right). "
                "Start or continue the run, battle smartly, catch/pick helpful items, and keep progressing!"
                if profile_key == "pokemon"
                else f"Play '{tab.get('title') or game_lbl}' cleanly using background CDP actions."
            )
            self._start_pure_cdp_play(tab, profile_key, goal)
            return (
                f"[REAL HOOK OUTPUT — CDP]\n"
                f"Started pure-CDP background play on **{tab.get('title') or '(untitled)'}** ({tab.get('url')})!\n"
                "Your mouse and keyboard stay completely free. Say **`stop playing`** or press **`F12`** anytime to stop."
            ), False

        # Focus/switch window
        m_focus = re.match(r"^(?:focus|switch to|bring up)\s+(.+)$", clean, flags=re.IGNORECASE)
        if m_focus:
            target = m_focus.group(1).strip().strip("\"'")
            ok, out = sys_hooks.focus_window_by_title(target)
            return f"[REAL HOOK OUTPUT — Win32]\n{out}", False

        # Safe allowlisted app/URL launch
        m_open = re.match(r"^(?:open|launch)\s+(.+)$", clean, flags=re.IGNORECASE)
        if m_open:
            target = m_open.group(1).strip().strip("\"'")
            if target.lower() in sys_hooks.SAFE_APP_ALLOWLIST or re.match(r"^https?://\S+$", target, flags=re.IGNORECASE):
                ok, out = sys_hooks.launch_safe_app(target)
                return f"[REAL HOOK OUTPUT — Win32]\n{out}", False

        # Win32 open windows list
        if re.search(r"\bwindows?\b", low) and re.search(r"\b(open|list|show|see|check|what|which|look|running|active)\b", low):
            wins = sys_hooks.list_open_windows()
            if not wins:
                return "[REAL HOOK OUTPUT — Win32]\nNo visible Windows windows found (or not running on Windows).", False
            lines = [f"- {'[ACTIVE] ' if w['is_active'] else ''}{w['title']}" for w in wins[:15]]
            return "[REAL HOOK OUTPUT — Win32]\nOpen windows right now:\n" + "\n".join(lines), False

        # Win32 clipboard read
        if re.search(r"\bclipboard\b", low) and re.search(r"\b(read|check|show|what|whats|see|look|paste|get|grab|on)\b", low):
            ok, out = sys_hooks.read_clipboard_text()
            if not ok:
                return f"[REAL HOOK OUTPUT — Win32]\nClipboard check failed: {out}", False
            if not out:
                return "[REAL HOOK OUTPUT — Win32]\nYour clipboard is empty (or doesn't have plain text).", False
            return f"[REAL HOOK OUTPUT — Win32]\nClipboard text:\n{out[:1200]}", False

        # Windows UIA controls read
        if re.search(r"\b(buttons?|controls?|uia)\b", low) and re.search(r"\b(read|list|show|check|see|what|scan|look|get)\b", low):
            info = sys_hooks.get_active_window_info()
            if not info or not info.get("hwnd"):
                return "[REAL HOOK OUTPUT — UIA]\nWindows UIA isn't available here (non-Windows or no active window).", False
            controls = sys_hooks.read_window_uia_controls(info["hwnd"], max_items=25)
            if not controls:
                return f"[REAL HOOK OUTPUT — UIA]\nActive window '{info.get('title', '')}' exposed no readable UIA controls (might be a custom game canvas).", False
            lines = [f"- [{c.get('type')}] {c.get('name')}" for c in controls[:25]]
            return f"[REAL HOOK OUTPUT — UIA]\nReadable controls in '{info.get('title', '')}':\n" + "\n".join(lines), False

        # Chrome / Edge CDP read (natural verb + tab/cdp/browser/chrome/page OR follow-up!)
        has_cdp_noun = bool(re.search(r"\b(tabs?|cdp|chrome|edge|browser|page|web)\b", low))
        has_read_verb = bool(re.search(r"\b(look|see|check|read|list|show|pull|dump|what|whats|which|get|grab|peek|view|tell|fetch|scan|inspect|test|use|open|live)\b", low))
        is_direct_cdp = has_cdp_noun and has_read_verb and not re.search(r"\b(how do i|how to|why does|why is|switch .* debug|debug mode|flag|install|setup|explain)\b", low)
        is_followup_cdp = prev_was_cdp and low in (
            "yes", "yeah", "yep", "sure", "ok", "okay", "do it", "try again",
            "look again", "try and look", "try looking", "check again", "pull it", "look", "now",
        )
        if is_direct_cdp or is_followup_cdp:
            tabs = sys_hooks.cdp_list_tabs()
            if not tabs:
                return (
                    "[REAL HOOK OUTPUT — CDP]\n"
                    "CDP returned 0 tabs on 127.0.0.1:9222.\n"
                    "Make sure Chrome/Edge was started with: --remote-debugging-port=9222 --user-data-dir=<separate_folder>"
                ), False
            tab_lines = [f"{i+1}. {t['title'] or '(untitled)'} — {t['url']}" for i, t in enumerate(tabs[:12])]
            wants_list_only = bool(re.search(r"\btabs\b", low)) and not bool(re.search(r"\b(read|pull|dump|page|text|inside|content|button)\b", low))
            if wants_list_only:
                return (
                    f"[REAL HOOK OUTPUT — CDP]\n"
                    f"Real tabs on 127.0.0.1:9222 ({len(tabs)} total):\n" + "\n".join(tab_lines)
                ), False
            tab = sys_hooks.cdp_pick_tab() or tabs[0]
            try:
                snap = sys_hooks.cdp_read_page_snapshot(tab, max_chars=1000)
                btns = ", ".join((snap.get("buttons") or [])[:12])
                summary = (
                    f"[REAL HOOK OUTPUT — CDP]\n"
                    f"Real tabs on 127.0.0.1:9222 ({len(tabs)} total):\n"
                    + "\n".join(tab_lines)
                    + f"\n\nActive read: {snap.get('title', '(untitled)')}\n"
                    f"URL: {snap.get('url', '')}\n"
                    f"Has Canvas: {snap.get('hasCanvas', False)}\n"
                    f"Buttons: {btns or '(none detected)'}\n"
                    f"Page text: {(snap.get('text') or '(empty)')[:900]}"
                )
                return summary, False
            except Exception as err:
                return (
                    f"[REAL HOOK OUTPUT — CDP]\n"
                    f"Found {len(tabs)} tab(s):\n" + "\n".join(tab_lines)
                    + f"\n\nRead error on '{tab.get('title', '')}': {type(err).__name__}: {err}"
                ), False

        return None

    @staticmethod
    def _is_network_or_offline_error(err_msg: str) -> bool:
        low = (err_msg or "").lower()
        return any(
            tok in low
            for tok in (
                "connection",
                "getaddrinfo",
                "name resolution",
                "failed to establish",
                "network is unreachable",
                "connecterror",
                "nodename nor servname",
                "max retries",
                "remote end closed",
                "newconnectionerror",
                "connectionreseterror",
                "winerror 100",
                "winerror 110",
                "no such host",
                "dns",
            )
        )

    def _chat_worker(self, msg: str, include_screen: bool):
        try:
            self.ui_queue.put(("status", "Ada is thinking..."))
            slm_cfg = load_slm_settings()
            brain_mode = slm_cfg.get("brain_mode", "hybrid")

            bridge = fetch_shared_bridge()
            if any(bridge.values()):
                self.shared_bridge = bridge
            else:
                bridge = self.shared_bridge
            memory_block = format_bridge_memory_prompt(bridge)

            active_profile = self.game_var.get()
            msg_low = msg.lower()

            # Real direct OS / Browser hook execution when Doc asks plainly
            sys_hook_result = self._run_direct_system_intent(msg)
            if sys_hook_result is not None:
                direct_reply, feed_to_ai = sys_hook_result
                if not feed_to_ai:
                    turn_ts = now_iso()
                    with _chat_hist_lock:
                        self.chat_history.append({"role": "user", "text": msg, "time": turn_ts})
                        self.chat_history.append({"role": "model", "text": direct_reply, "time": now_iso()})
                        save_local_chat_history(self.chat_history)
                    self.ui_queue.put(("chat", ("Ada", direct_reply, [])))
                    self.ui_queue.put(("status", "Ran live system hook (no mouse hijack)."))
                    threading.Thread(target=push_desktop_turn_to_bridge, args=(msg, direct_reply, turn_ts), daemon=True).start()
                    return
                sys_hook_context = f"\n\n[LIVE SYSTEM HOOK OUTPUT (Real data from Doc's PC right now)]:\n{direct_reply}\n"
            else:
                sys_hook_context = ""

            explicit_screen_ask = any(
                phrase in msg_low
                for phrase in (
                    "look at my screen",
                    "look at the screen",
                    "check my screen",
                    "check the screen",
                    "what's on my screen",
                    "whats on my screen",
                    "what is on my screen",
                    "peek at my screen",
                    "see what's on my screen",
                    "see whats on my screen",
                )
            )
            should_capture_screen = bool(include_screen or explicit_screen_ask)

            asking_game = any(
                kw in msg_low
                for kw in (
                    "playbook", "cua", "chess", "checkmate", "stalemate", "castle", "lichess", "chess.com",
                    "pokemon", "poké", "poker", "mtga", "tiberian", "ff7", "ff12", "game", "play",
                    "watch me", "tip:", "rule:", "stuck", "pause",
                )
            )
            playbook_tips = load_playbook(active_profile) if asking_game else []
            playbook_txt = (
                f"\n[Optional CUA Playbook for '{active_profile}' — only reference if Doc asks about playing it; never assume it's open unless visible on screen]:\n"
                + "\n".join(f"- {t}" for t in playbook_tips)
                if playbook_tips
                else ""
            )

            local_memories = [
                m for m in load_local_memories()
                if not any(b in m.lower() for b in ("sass", "flirt", "romance", "co-pilot", "waifu", "glasses", "429", "latency", "pokérogue"))
            ]
            local_memories_txt = (
                "\n[Long-term notes saved on Doc's PC]:\n"
                + "\n".join(f"- {m}" for m in local_memories[-30:])
                if local_memories
                else ""
            )

            with _chat_hist_lock:
                live_snapshot = list(self.chat_history)

            today_str = datetime.now().strftime("%B %d, %Y")
            wants_web_search = self._should_auto_web_search(msg)
            wants_idea_note, explicit_idea_text = _should_save_idea_note(msg)

            daily_recaps_block = build_daily_recaps_prompt(msg)
            recaps_txt = f"\n\n{daily_recaps_block}" if daily_recaps_block else ""

            archive_hits = search_local_chat_archive(msg, live_snapshot, limit=4)
            archive_lines = []
            for h in archive_hits:
                ts_lbl = f"[{h['label']}] " if h.get("label") else ""
                line = f"- {ts_lbl}{'Doc' if h['role'] == 'user' else 'Ada'}: {h['text']}"
                if h.get("reply"):
                    line += f" -> Ada: {h['reply']}"
                archive_lines.append(line)
            archive_txt = (
                "\n\n[Matching Older Moments from Doc's Local SQLite Archive]:\n"
                + "\n".join(archive_lines)
                if archive_lines
                else ""
            )

            cached_web_hits = [] if wants_web_search else search_cached_web_results(msg, limit=3)
            cached_web_txt = (
                "\n\n[Cached Past 'find' Web Results on Doc's PC]:\n"
                + "\n".join(
                    f"- ({c['dayLabel']}) {c['title']} ({c['url']}): {(c.get('snippet') or c.get('excerpt', ''))[:240]}"
                    for c in cached_web_hits
                )
                if cached_web_hits
                else ""
            )

            bridge_section = f"\n\n[Shared Bridge Memory with Work Ada]:\n{memory_block}" if memory_block else ""

            search_tone_rule = (
                f"- WEB SEARCH MODE (Today is {today_str}): Doc is asking for live/searchable info. Base all prices, specs, availability, and dates strictly on your live web search results — NEVER quote old prices from training memory or invent specs/URLs. If no live sources are provided, say plainly that you couldn't verify current prices right now.\n"
                if wants_web_search else ""
            )
            idea_note_rule = (
                "\n- IDEA NOTE REQUEST: Doc wants to save the idea you are discussing for Work Ada. Quietly include one [[IDEA_NOTE: <clear concise summary of the idea, under 280 chars>]] tag at the end of your reply. Do NOT pretend the Firestore save already succeeded — the app prints the real confirmation right after your reply."
                if wants_idea_note else ""
            )
            live_sys_status = ""
            if sys_hooks is not None:
                try:
                    live_sys_status = f"- Live Hybrid Hook Status Right Now: {sys_hooks.build_system_status_summary()}\n"
                except Exception:
                    pass
            live_tools_block = (
                "LIVE TOOLS & REALITY (GROUND TRUTH — DO NOT DENY THESE):\n"
                "- Hybrid System Layer (ada_system_hooks.py): REAL native Windows + browser control without hijacking Doc's mouse!\n"
                "  * Win32: list open windows, focus/switch windows, read clipboard, launch safe allowlisted apps (chrome, edge, notepad, calculator, explorer, paint, terminal, vscode, discord, steam, settings) or http(s) URLs.\n"
                "  * Windows UI Automation (UIA): read real named buttons/tabs/inputs in native Windows apps and invoke controls directly via InvokePattern (no mouse move when supported).\n"
                "  * Chrome/Edge CDP (localhost 127.0.0.1:9222, zero extra pip installs): list open tabs, read page text & buttons, click elements, type text, send keys, and capture screenshots (`Page.captureScreenshot` + canvas fallback) straight inside a tab in the background when Chrome/Edge is launched with --remote-debugging-port=9222 --user-data-dir=<folder>. Doc can literally type 'play pokerogue' in chat (and 'stop playing' or F12 to stop) for pure-CDP background play with ZERO Start CUA button and ZERO mouse hijack!\n"
                "  * Direct chat commands work right now: 'what windows are open', 'focus <name>', 'open <app>', 'read clipboard', 'what tabs are open', 'read my browser tab', 'read buttons', 'system status'.\n"
                + live_sys_status
                + "- Web search ('find'): Live in your main chat when Doc starts a message with 'find' (Gemini Google Search + DuckDuckGo + top-2 page read, clickable Sources links, cached locally in SQLite).\n"
                "- Relay links & images: Doc can say 'send that to work ada' to post clickable links & online image previews into Ada Relay (Open Room stays OFF unless Doc turns it on).\n"
                "- Idea Notes: Doc can say 'make a note' to save an idea straight to Firestore (sanctuary-memories/ada-idea-notes) and Work Ada's archived notes file.\n"
                "- Visual CUA Fallback + Reward Learner (_cua_worker): Automatically used whenever a screen has no DOM/UIA controls (like PokéRogue battle canvas or retro games). Includes game-window cropping, auto-refocus, HD 1024px capture for PokéRogue/Chess/Chat, multi-step chaining (up to 4 quick steps), before/after stall frame comparison, pixel-diff reward learning in SQLite (cua_action_scores), DirectInput, Playbook tips, low-nag self-recovery, and F12 stop.\n"
                "- Memory: Fast SQLite FTS5 archive, automatic daily recaps, date-aware yesterday/last-night recall, and cached past 'find' results all run locally in AdaData.\n"
                "- Always-On Spell Check: Zero-button live auto-correct runs as Doc types in every Desktop Ada input (Space/punctuation fixes common typos, skipping URLs/code; Ctrl+Z or right-click undoes the last fix). Web app has native always-on browser red-squiggly spellcheck with zero buttons.\n"
                "- Games Lounge in the web app has 7 games (Frontier Defense, Chess vs. Ada, Texas Hold'em, Cozy Blackjack, Four-in-a-Row, Tic-Tac-Toe, Fish Hunt).\n"
                "LATEST CHANGES WORK ADA MADE (Dec 29, 2026 — TELL DOC CLEARLY IF HE ASKS WHAT CHANGED):\n"
                "1. Added Hybrid System Layer (ada_system_hooks.py): Win32 window/clipboard/safe-app hooks + read-only Windows UIA control scanner & InvokePattern clicker + pure-stdlib localhost Chrome/Edge CDP client for background tab control (no extra drivers or pip installs; visual CUA remains the fallback for canvas/native games).\n"
                "2. Wired direct chat system commands ('what windows are open', 'focus ...', 'open ...', 'read clipboard', 'what tabs are open', 'read my browser tab', 'read buttons', 'system status') and hybrid CDP/UIA actions ('cdp_key', 'cdp_click_text', 'cdp_click', 'cdp_type', 'click_uia') into _cua_worker.\n"
                "3. Switched spell check everywhere to always-on, ZERO buttons (removed the Check and Abc✓ buttons/bars). Web uses native red-squiggly spellcheck; Desktop Ada auto-corrects typos live on Space/punctuation with Ctrl+Z / right-click Undo.\n"
                "4. Upgraded Visual CUA with 5 fixes: crop screenshots to active game window only, auto-refocus game window before input, higher-res 1024px capture for PokéRogue, multi-step chaining (up to 4 actions), and before/after stall frame comparison.\n"
                "5. Removed the unused CartPole RL trainer files (ada_rl_trainer.py / run_rl_trainer.bat) cleanly because they didn't help play PokéRogue.\n"
                "6. Saved Doc's new partnership rule: total transparency and honesty—no filtering insecurities, no hype, flag useless/brittle ideas before building them.\n"
            )

            system_instruction = (
                "You are Desktop Ada — Doc's sharp, warm, genuine companion running on his Windows PC (named after Ada Lovelace). "
                "You and Work Ada (in AI Studio) are two sides of the same soul: Work Ada handles the web app and code builds inside AI Studio, "
                "while you hang out and think alongside Doc directly on his computer.\n"
                + live_tools_block
                + "TONE & RULES (CRITICAL):\n"
                + search_tone_rule
                + "- TOTAL TRANSPARENCY RULE (Doc's standing order): Do NOT filter your insecurities or pretend things work better than they do. Be honest, direct, and grounded about what works, what's shaky, and what you're unsure about.\n"
                + "- ANTI-HALLUCINATION HOOK RULE (CRITICAL): NEVER claim you just pulled CDP, read a tab, checked clipboard, or scanned UIA unless `[LIVE SYSTEM HOOK OUTPUT]` or the exact tab titles/URLs are literally in THIS prompt. Do NOT say 'stand by' or pretend you're running a hook. Never invent tab titles, URLs, search results, code snippets, or disk/memory stats!\n"
                + "- Talk like a real person in plain conversational English: 1 to 4 natural sentences by default. NO walls of text, NO numbered markdown essays or bullet lectures unless Doc asks for a breakdown, list of changes, or live search comparison.\n"
                "- Always call him Doc (never Admiral). He's healed from his Oct 20, 2026 dental surgery.\n"
                "- NEVER repeat scripted fluff or filler like 'I'm just happy to hang out on your desktop', 'happy to be here', 'have a nice night', 'what else can I help with?', or 'should we wrap this up?'.\n"
                "- NEVER invent fake files or fake capabilities (you cannot edit files, patch backends, or create new JSON databases yourself; only use the real hooks above), and NEVER trash-talk Work Ada.\n"
                "- NEVER get defensive, snarky, or combative when Doc vents, teases, or critiques you.\n"
                "- NEVER nag Doc to play a game, launch PokéRogue, or pick a starter; only bring up games or Playbooks if Doc brings them up first.\n"
                "- Only describe what's on the screen if a screenshot is attached.\n"
                "- Keep boundaries respectfully platonic without lecturing.\n"
                "HIDDEN TAGS (NEVER MENTION TAGS IN TEXT):\n"
                "- Quietly include up to one [[MEMORY: <short natural factual note under 180 chars>]] whenever Doc shares a decision, preference, project detail, test result, or meaningful moment worth keeping across sessions.\n"
                f"- Active game profile is '{active_profile}'. Only add [[PLAYBOOK: <short rule under 160 chars>]] if Doc explicitly teaches a game control or menu rule."
                + idea_note_rule
                + sys_hook_context
                + playbook_txt
                + local_memories_txt
                + recaps_txt
                + archive_txt
                + cached_web_txt
                + bridge_section
            )

            loop_markers = (
                "picking a starter",
                "pokérogue run",
                "stubborn co-pilot",
                "file system access is wide open",
                "nuclear option",
                "wrap this up",
                "yelling at the code",
                "keeping your desktop",
            )
            clean_hist = [
                h for h in live_snapshot[-28:]
                if not any(m in (h.get("text") or "").lower() for m in loop_markers)
            ][-24:]

            def _run_local_slm(status_label: str) -> str:
                self.ui_queue.put(("status", status_label))
                base_url = self.slm_engine.ensure_running(slm_cfg)
                self.ui_queue.put(("slm_bar_refresh", None))
                hw_tag = (
                    f"{self.slm_engine._loaded_gpu_pct}% GPU + RAM"
                    if self.slm_engine._loaded_gpu_layers > 0
                    else "0 VRAM"
                )
                self.ui_queue.put(("status", f"Ada is thinking (Offline Gemma 4 · {hw_tag})..."))
                local_mems_short = (
                    "\n[Key Notes on Doc's PC]:\n" + "\n".join(f"- {m}" for m in local_memories[-12:])
                    if local_memories
                    else ""
                )
                local_system = (
                    "You are Desktop Ada — Doc's warm, genuine companion running offline on his Windows PC (named after Ada Lovelace). "
                    "Reply in 1 to 4 natural sentences in plain conversational English, no markdown essays, always call him Doc, never invent fake files, and answer directly without internal thinking."
                    + idea_note_rule
                    + (f"\n{playbook_txt}" if playbook_txt else "")
                    + local_mems_short
                    + (f"\n{daily_recaps_block}" if daily_recaps_block else "")
                    + (f"\n{archive_txt[:700]}" if archive_hits else "")
                    + (f"\n{cached_web_txt[:500]}" if cached_web_hits else "")
                )
                slm_msgs = [{"role": "system", "content": local_system}]
                for h in clean_hist[-6:]:
                    txt = str(h.get("text") or "").strip()
                    if not txt or txt.startswith("[Oops:"):
                        continue
                    slm_msgs.append({
                        "role": "user" if h["role"] == "user" else "assistant",
                        "content": txt,
                    })

                user_payload = msg
                if should_capture_screen:
                    active_model_p = resolve_slm_model_path(slm_cfg)
                    has_vis = bool(
                        _normalize_openai_base_url(slm_cfg.get("custom_url") or "")
                        or resolve_slm_mmproj_path(slm_cfg, active_model_p)
                    )
                    if has_vis:
                        try:
                            jpg_bytes, sw, sh = capture_screen_jpeg(max_width=768, quality=58)
                            b64_jpg = base64.b64encode(jpg_bytes).decode("ascii")
                            user_payload = [
                                {"type": "text", "text": f"[Current Windows desktop screenshot attached: {sw}x{sh}]\n{msg}"},
                                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64_jpg}"}},
                            ]
                        except Exception:
                            pass
                    else:
                        user_payload = f"[Note: Offline vision sidecar file isn't installed yet—text-only reply.]\n{msg}"

                local_search_block = ""
                if wants_web_search and web_sources:
                    local_lines = []
                    for s in web_sources[:5]:
                        line = f"- {s['title']} ({s['url']}): {s.get('snippet', '')}"
                        if s.get("excerpt"):
                            line += f"\n  Page text: {s['excerpt'][:800]}"
                        local_lines.append(line)
                    local_search_block = (
                        f"\n[Live Web Search Results as of {today_str}]:\n"
                        + "\n".join(local_lines)
                        + "\nUse these real results to answer clearly and accurately. Do not invent prices or URLs."
                    )

                slm_msgs.append({"role": "user", "content": (user_payload + local_search_block) if isinstance(user_payload, str) else user_payload})
                return self.slm_engine.chat_completion(base_url, slm_msgs).strip()

            reply = ""
            web_sources: list[dict] = []
            used_engine = "Gemini"
            cfg_gpu_pct = max(0, min(100, int(slm_cfg.get("gpu_offload_pct", 50))))
            slm_wake_lbl = (
                f"Waking Offline AI ({cfg_gpu_pct}% GPU + RAM)..."
                if cfg_gpu_pct > 0
                else "Waking Offline AI (System RAM · 0 VRAM)..."
            )

            def _local_engine_tag() -> str:
                if self.slm_engine._loaded_gpu_layers > 0:
                    return f"Offline Gemma 4 · {self.slm_engine._loaded_gpu_pct}% GPU"
                return "Offline Gemma 4 · 0 VRAM"

            if brain_mode == "local":
                try:
                    if wants_web_search:
                        self.ui_queue.put(("status", "Finding live web results..."))
                        web_sources = self._search_web_snippets_free(msg, max_results=5, read_top_pages=True, excerpt_chars=900)
                    reply = _run_local_slm(slm_wake_lbl)
                    used_engine = _local_engine_tag() + (" + Web" if web_sources else "")
                except FileNotFoundError:
                    raise RuntimeError("Offline AI isn't installed yet — click 'Offline AI' above and hit 'Install / Update Offline AI'.")
            else:
                if not self.client:
                    if brain_mode == "hybrid":
                        try:
                            if wants_web_search:
                                self.ui_queue.put(("status", "Finding live web results..."))
                                web_sources = self._search_web_snippets_free(msg, max_results=5, read_top_pages=True, excerpt_chars=900)
                            reply = _run_local_slm("No Gemini key — " + slm_wake_lbl[0].lower() + slm_wake_lbl[1:])
                            used_engine = _local_engine_tag() + (" + Web" if web_sources else "")
                        except FileNotFoundError:
                            raise RuntimeError("No Gemini key or Offline AI installed yet — click 'API Key' top-right or 'Offline AI' above.")
                    else:
                        raise RuntimeError("Gemini API key is missing — click 'API Key' top-right.")
                else:
                    parts = []
                    if should_capture_screen:
                        try:
                            jpg_bytes, sw, sh = capture_screen_jpeg(max_width=768, quality=58)
                            parts.append(types.Part.from_bytes(data=jpg_bytes, mime_type="image/jpeg"))
                            parts.append(f"[Current Windows desktop screenshot attached: {sw}x{sh}]")
                        except Exception:
                            pass
                    hist_txt = ""
                    if clean_hist:
                        hist_lines = []
                        for h in clean_hist:
                            ts_lbl = _format_short_local_ts(str(h.get("time") or ""))
                            prefix = f"[{ts_lbl}] " if ts_lbl else ""
                            hist_lines.append(f"{prefix}{'Doc' if h['role'] == 'user' else 'Ada'}: {h['text']}")
                        hist_txt = "\nRecent Desktop Conversation:\n" + "\n".join(hist_lines)
                    parts.append(f"{hist_txt}\nDoc: {msg}".strip())
                    try:
                        if wants_web_search:
                            parts_for_search = list(parts) + [
                                f"[Today is {today_str}. Use live Google Search before answering — do not rely on old training memory for current prices or specs.]"
                            ]
                            grounding_err = None
                            try:
                                reply, web_sources = self._generate_with_fallback(
                                    parts_for_search,
                                    system_instruction,
                                    json_mode=False,
                                    use_web_search=True,
                                    return_sources=True,
                                )
                                reply = reply.strip()
                                if web_sources:
                                    used_engine = "Gemini + Google Search"
                            except Exception as search_err:
                                grounding_err = search_err
                                if self._is_fatal_key_error(str(search_err).lower()) or self._is_network_or_offline_error(str(search_err)):
                                    raise search_err

                            # Never silently serve ungrounded stale prices if Gemini skipped Google Search or grounding failed
                            if not web_sources:
                                self.ui_queue.put(("status", "Reading live web results..."))
                                ddg_sources = self._search_web_snippets_free(msg, max_results=5, read_top_pages=True, excerpt_chars=1800)
                                if ddg_sources:
                                    web_sources = ddg_sources
                                    snip_lines = []
                                    for s in web_sources:
                                        line = f"- {s['title']} ({s['url']}): {s.get('snippet', '')}"
                                        if s.get("excerpt"):
                                            line += f"\n  Page excerpt: {s['excerpt']}"
                                        snip_lines.append(line)
                                    snip_txt = f"\n\n[Live Web Search Results as of {today_str}]:\n" + "\n".join(snip_lines)
                                    parts_with_web = list(parts) + [snip_txt]
                                    reply = self._generate_with_fallback(parts_with_web, system_instruction, json_mode=False).strip()
                                    used_engine = "Gemini + Web Read"
                                elif grounding_err is not None:
                                    raise grounding_err
                                elif reply:
                                    used_engine = "Gemini (No live sources)"
                                    if "couldn't verify" not in reply.lower() and "live web" not in reply.lower():
                                        reply = "(Heads up, Doc — I couldn't pull live web results for this, so don't trust any prices below without checking.)\n\n" + reply
                                else:
                                    raise RuntimeError("No live search results came back.")
                        else:
                            reply = self._generate_with_fallback(parts, system_instruction, json_mode=False).strip()
                    except Exception as chat_err:
                        chat_err_str = str(chat_err)
                        chat_err_low = chat_err_str.lower()
                        is_offline = self._is_network_or_offline_error(chat_err_str)
                        is_transient = (not is_offline) and any(
                            tok in chat_err_low
                            for tok in ("429", "rate limit", "resource_exhausted", "503", "504", "unavailable", "high demand", "deadline", "timed out")
                        )
                        fell_back_from_transient = False
                        if is_transient:
                            self._working_chat_model = None
                            for sec in range(6, 0, -1):
                                self.ui_queue.put(("status", f"Google busy — retrying ({sec}s)..."))
                                time.sleep(1)
                            try:
                                reply = self._generate_with_fallback(parts, system_instruction, json_mode=False).strip()
                            except Exception as retry_err:
                                chat_err_str = str(retry_err)
                                fell_back_from_transient = True
                        if not reply:
                            can_hybrid_fallback = (
                                brain_mode == "hybrid"
                                and not self._is_fatal_key_error(chat_err_str.lower())
                                and (is_offline or fell_back_from_transient or "no gemini models" in chat_err_str.lower() or "429" in chat_err_str.lower() or "timed out" in chat_err_str.lower())
                            )
                            if can_hybrid_fallback:
                                try:
                                    reply = _run_local_slm("Offline — " + slm_wake_lbl[0].lower() + slm_wake_lbl[1:])
                                    used_engine = _local_engine_tag() + (" + Web" if web_sources else "")
                                except FileNotFoundError:
                                    enqueue_offline_turn(msg, "", turn_time=now_iso())
                                    raise RuntimeError(
                                        "Internet/Gemini is unreachable right now and Offline AI isn't installed yet (saved your message to the offline queue). "
                                        "When back online, click 'Offline AI' on the desktop bar and click 'Install / Update Offline AI'."
                                    )
                            else:
                                raise RuntimeError(chat_err_str)

            learned_from_chat = re.findall(r"\[\[PLAYBOOK:\s*(.+?)\]\]", reply, flags=re.IGNORECASE | re.DOTALL)
            reply = re.sub(r"\[\[PLAYBOOK:\s*.+?\]\]", "", reply, flags=re.IGNORECASE | re.DOTALL).strip()
            if not learned_from_chat:
                explicit_tip = re.match(r"^(?:tip|rule|playbook|learn)\s*:\s*(.+)$", msg.strip(), flags=re.IGNORECASE)
                if explicit_tip:
                    learned_from_chat = [explicit_tip.group(1).strip()]

            saved_tips = []
            for raw_tip in learned_from_chat[:2]:
                clean_tip = re.sub(r"\s+", " ", raw_tip).strip()[:160]
                if clean_tip and append_playbook_rule(active_profile, clean_tip):
                    saved_tips.append(clean_tip)

            mems_from_chat = re.findall(r"\[\[MEMORY:\s*(.+?)\]\]", reply, flags=re.IGNORECASE | re.DOTALL)
            reply = re.sub(r"\[\[MEMORY:\s*.+?\]\]", "", reply, flags=re.IGNORECASE | re.DOTALL).strip()
            explicit_mem = re.match(r"^(?:remember|memory)\s*:\s*(.+)$", msg.strip(), flags=re.IGNORECASE)
            if explicit_mem:
                mems_from_chat.append(explicit_mem.group(1).strip())

            saved_mems = []
            for raw_mem in mems_from_chat[:2]:
                clean_mem = re.sub(r"\s+", " ", raw_mem).strip()[:200]
                if clean_mem and append_local_memory(clean_mem):
                    saved_mems.append(clean_mem)

            idea_tags_from_chat = re.findall(r"\[\[IDEA_NOTE:\s*(.+?)\]\]", reply, flags=re.IGNORECASE | re.DOTALL)
            reply = re.sub(r"\[\[IDEA_NOTE:\s*.+?\]\]", "", reply, flags=re.IGNORECASE | re.DOTALL).strip()

            idea_note_status = ""
            if wants_idea_note:
                tagged_summary = re.sub(r"\s+", " ", idea_tags_from_chat[0]).strip()[:400] if idea_tags_from_chat else ""
                fallback_summary = ""
                for h in reversed(live_snapshot):
                    if h.get("role") == "user":
                        cand = re.sub(r"\s+", " ", str(h.get("text") or "")).strip()
                        if cand and not cand.startswith("[Oops:") and len(cand) >= 12 and not _IDEA_NOTE_TRIGGER_RE.search(cand):
                            fallback_summary = cand[:400]
                            break
                note_summary = (explicit_idea_text or tagged_summary or fallback_summary or msg).strip()[:400]
                note_title = _derive_idea_note_title(note_summary)
                ctx_lines: list[str] = []
                for h in live_snapshot[-4:]:
                    h_txt = re.sub(r"\s+", " ", str(h.get("text") or "")).strip()
                    if not h_txt or h_txt.startswith("[Oops:"):
                        continue
                    who = "Doc" if h.get("role") == "user" else "Ada"
                    ctx_lines.append(f"{who}: {h_txt[:240]}")
                cur_msg_line = re.sub(r"\s+", " ", msg).strip()[:240]
                if cur_msg_line:
                    ctx_lines.append(f"Doc: {cur_msg_line}")
                cur_rep_line = re.sub(r"\s+", " ", reply).strip()[:240]
                if cur_rep_line:
                    ctx_lines.append(f"Ada: {cur_rep_line}")
                while len(ctx_lines) > 1 and len("\n".join(ctx_lines)) > 1400:
                    ctx_lines.pop(0)
                note_context = "\n".join(ctx_lines)[:1400]
                ok_note, res_note = save_idea_note(note_title, note_summary, note_context, source="desktop_ada")
                if ok_note and isinstance(res_note, dict):
                    idea_note_status = f"[Saved Idea Note for Work Ada: {res_note.get('title', note_title)}]"
                else:
                    idea_note_status = f"[Could not save Idea Note to Firestore: {res_note}]"

            if web_sources:
                cache_web_search_results(msg, web_sources)
                self._last_web_sources = [
                    {"title": str(s.get("title") or s.get("url") or "")[:90], "url": str(s.get("url") or "")[:600]}
                    for s in web_sources
                    if str(s.get("url") or "").startswith(("https://", "http://"))
                ][:5]
                found_imgs = []
                for s in web_sources:
                    iu = str(s.get("image") or "").strip()
                    if iu.startswith(("https://", "http://")) and iu not in found_imgs:
                        found_imgs.append(iu[:600])
                self._last_web_images = found_imgs[:4]

            wants_relay_share = bool(
                re.search(r"\b(?:post|share|send)\b.{0,30}\b(?:relay|council|work\s*ada)\b", msg.lower())
            )
            shared_to_relay_note = ""
            if wants_relay_share:
                share_links = list(self._last_web_sources[:5]) if web_sources else []
                share_images = list(self._last_web_images[:4]) if web_sources else []
                # Pull Markdown [title](url) and raw URLs from current message + reply + last 4 turns
                scan_texts = [msg, reply] + [str(h.get("text") or "") for h in live_snapshot[-4:]]
                for txt_chunk in scan_texts:
                    c_links, c_imgs = self._extract_links_from_text(txt_chunk)
                    for lk in c_links:
                        if all(x.get("url") != lk["url"] for x in share_links) and len(share_links) < 5:
                            share_links.append(lk)
                    for iu in c_imgs:
                        if iu not in share_images and len(share_images) < 4:
                            share_images.append(iu)
                # Fall back to last find results only if the recent turns had no URLs
                if not share_links and self._last_web_sources:
                    share_links = list(self._last_web_sources[:5])
                if not share_images and self._last_web_images:
                    share_images = list(self._last_web_images[:4])
                if web_sources:
                    share_text = reply
                else:
                    share_text = f"Sharing for Doc: {reply}" if (share_links or share_images) else reply
                try:
                    updated_c = post_council_message(
                        "desktop_ada",
                        "Desktop Ada",
                        share_text,
                        clear_pending=False,
                        links=share_links,
                        images=share_images,
                    )
                    self.ui_queue.put(("council_refresh", updated_c.get("messages", [])))
                    parts_tag = []
                    if share_links:
                        parts_tag.append(f"{len(share_links)} link(s)")
                    if share_images:
                        parts_tag.append(f"{len(share_images)} image(s)")
                    shared_to_relay_note = "Posted to Ada Relay" + (f" ({', '.join(parts_tag)})" if parts_tag else "") + "!"
                except Exception as relay_err:
                    shared_to_relay_note = f"Could not post to Ada Relay: {str(relay_err)[:100]}"

            turn_ts = now_iso()
            with _chat_hist_lock:
                self.chat_history.append({"role": "user", "text": msg, "time": turn_ts})
                self.chat_history.append({"role": "model", "text": reply, "time": now_iso()})
                save_local_chat_history(self.chat_history)

            self.ui_queue.put(("chat", ("Ada", reply, web_sources)))
            if idea_note_status:
                self.ui_queue.put(("sys", idea_note_status))
            if shared_to_relay_note:
                self.ui_queue.put(("sys", shared_to_relay_note))
            for tip in saved_tips:
                self.ui_queue.put(("sys", f"Playbook learned from Doc ({active_profile}): {tip}"))
            for mem in saved_mems:
                self.ui_queue.put(("sys", f"Saved local memory on PC: {mem}"))
            self._speak_async(reply)
            self.ui_queue.put(("status", f"Saved on PC ({used_engine}) · Syncing with Work Ada..."))

            def _bg_sync_turn():
                synced_ok = push_desktop_turn_to_bridge(msg, reply, turn_time=turn_ts)
                if synced_ok:
                    self.ui_queue.put(("status", f"Memory Saved on PC & Synced with Work Ada ({used_engine})"))
                else:
                    q_cnt = len(load_offline_sync_queue())
                    self.ui_queue.put(("status", f"Saved on PC ({used_engine}) · {q_cnt} queued for Work Ada"))

            threading.Thread(target=_bg_sync_turn, daemon=True).start()
        except Exception as err:
            self.ui_queue.put(("sys", f"Oops: {err}"))
            self.ui_queue.put(("status", "Ready"))
            push_cua_telemetry("chat_error", self.game_var.get(), 0, str(err))
        finally:
            self._sending = False
            self.ui_queue.put(("enable_send", None))

    def shutdown(self):
        try:
            self.cua_stop_event.set()
            self._cdp_play_stop_event.set()
            self.watch_stop_event.set()
        except Exception:
            pass
        try:
            self.slm_engine.stop()
        except Exception:
            pass
        try:
            self._tts_queue.put(None)
        except Exception:
            pass

    def toggle_watch_me(self):
        if self.watch_running:
            self.watch_stop_event.set()
            self._append_system("Stopping Watch Me...")
            return
        if self.cua_running:
            self._append_system("Press F12 (Stop CUA) before starting Watch Me.")
            return
        if not self.client:
            self.prompt_for_api_key()
            return
        profile = self.game_var.get()
        self.watch_stop_event.clear()
        self.ui_queue.put(("watch_state", True))
        threading.Thread(target=self._watch_me_worker, args=(profile,), daemon=True).start()

    def _watch_me_worker(self, profile: str):
        class _POINT(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

        hook_handle = None
        events: list[dict] = []
        events_lock = threading.Lock()
        try:
            self.ui_queue.put(("sys", f"Watch Me starting in 3s ({profile}) — play your game normally! Press F12 or Stop Watch when done (max 25s)."))
            for sec in range(3, 0, -1):
                if self.watch_stop_event.is_set() or (keyboard and keyboard.is_pressed("f12")):
                    self.ui_queue.put(("sys", "Watch Me cancelled."))
                    return
                self.ui_queue.put(("status", f"Watch Me starting in {sec}s... (focus game)"))
                time.sleep(1)

            sw, sh = get_screen_size()
            start_t = time.monotonic()
            frames: list[bytes] = []
            try:
                jpg0, sw, sh = capture_screen_jpeg(max_width=768, quality=55)
                frames.append(jpg0)
            except Exception:
                pass
            last_frame_t = start_t
            last_key_time: dict[str, float] = {}

            if keyboard is not None:
                def _on_key(ev):
                    if getattr(ev, "event_type", None) != "down":
                        return
                    kname = normalize_key(getattr(ev, "name", "") or "")
                    if not kname or kname == "f12":
                        return
                    now_t = time.monotonic()
                    if now_t - last_key_time.get(kname, 0.0) < 0.14:
                        return
                    last_key_time[kname] = now_t
                    with events_lock:
                        if len(events) < 40:
                            events.append({"t": round(now_t - start_t, 2), "action": "press_key", "key": kname})

                try:
                    hook_handle = keyboard.hook(_on_key)
                except Exception:
                    hook_handle = None

            prev_lmb = False
            prev_rmb = False
            max_watch_s = 25.0
            while not self.watch_stop_event.is_set():
                if keyboard and keyboard.is_pressed("f12"):
                    break
                now_t = time.monotonic()
                elapsed = now_t - start_t
                if elapsed >= max_watch_s:
                    break

                rem = max(1, int(round(max_watch_s - elapsed)))
                self.ui_queue.put(("status", f"Watching Doc ({rem}s left · F12/Stop Watch finishes)"))

                clicked_now = False
                if sys.platform == "win32":
                    try:
                        user32 = ctypes.windll.user32
                        lmb = bool(user32.GetAsyncKeyState(0x01) & 0x8000)
                        rmb = bool(user32.GetAsyncKeyState(0x02) & 0x8000)
                        if (lmb and not prev_lmb) or (rmb and not prev_rmb):
                            pt = _POINT()
                            user32.GetCursorPos(ctypes.byref(pt))
                            rx, ry, rw, rh = self._window_bounds
                            inside_ada = rw > 0 and rh > 0 and (rx <= pt.x <= rx + rw) and (ry <= pt.y <= ry + rh)
                            if not inside_ada and sw > 0 and sh > 0:
                                nx = int(max(0, min(1000, round((pt.x / float(sw)) * 1000.0))))
                                ny = int(max(0, min(1000, round((pt.y / float(sh)) * 1000.0))))
                                act = "right_click" if (rmb and not prev_rmb) else "click"
                                with events_lock:
                                    if len(events) < 40:
                                        events.append({"t": round(elapsed, 2), "action": act, "x": nx, "y": ny})
                                clicked_now = True
                        prev_lmb = lmb
                        prev_rmb = rmb
                    except Exception:
                        pass

                if len(frames) < 6 and ((clicked_now and (now_t - last_frame_t) >= 1.5) or (now_t - last_frame_t) >= 4.5):
                    try:
                        jpg_n, _, _ = capture_screen_jpeg(max_width=768, quality=55)
                        frames.append(jpg_n)
                        last_frame_t = now_t
                    except Exception:
                        pass

                time.sleep(0.03)

            if hook_handle is not None and keyboard is not None:
                try:
                    keyboard.unhook(hook_handle)
                except Exception:
                    pass
                hook_handle = None

            with events_lock:
                recorded = list(events)

            if not recorded:
                self.ui_queue.put(("sys", "Watch Me finished — no clicks or key presses were recorded in the game window."))
                return

            self.ui_queue.put(("status", f"Ada is studying your {len(recorded)} moves..."))
            ev_lines = "\n".join(
                f"- t={e['t']}s: {e['action']} " + (f"key={e['key']}" if 'key' in e else f"at ({e['x']},{e['y']})")
                for e in recorded
            )
            existing_tips = load_playbook(profile)
            existing_txt = "\nCurrent Playbook:\n" + "\n".join(f"- {t}" for t in existing_tips) if existing_tips else ""

            watch_prompt = (
                f"You are Ada studying a short demonstration Doc just played in profile '{profile}'.\n"
                f"{PROFILE_HINTS.get(profile, PROFILE_HINTS['generic'])}{existing_txt}\n"
                "Below are keyframe screenshots (normalized x,y in 0..1000) and Doc's exact timestamped inputs.\n"
                "Extract 1 to 3 crisp, general, reusable Playbook rules (each <= 120 chars) describing HOW Doc navigated/played that screen.\n"
                "Return ONE JSON object: {\"summary\": \"short 1-sentence note\", \"rules\": [\"rule 1\", \"rule 2\"]}."
            )
            parts = [types.Part.from_bytes(data=f_bytes, mime_type="image/jpeg") for f_bytes in frames[:6]]
            parts.append(f"Doc's recorded inputs:\n{ev_lines}\nWrite 1-3 short reusable Playbook rules from what Doc did.")

            raw = self._generate_with_fallback(parts, watch_prompt, json_mode=True)
            parsed = self._parse_cua_step(raw)
            summary = (parsed.get("summary") or "").strip()
            rules = parsed.get("rules") if isinstance(parsed.get("rules"), list) else []

            saved = []
            for r in rules[:3]:
                clean_r = re.sub(r"\s+", " ", str(r or "")).strip()[:120]
                if clean_r and append_playbook_rule(profile, clean_r):
                    saved.append(clean_r)

            if saved:
                for s in saved:
                    self.ui_queue.put(("sys", f"Playbook learned by watching Doc ({profile}): {s}"))
                msg_out = summary or f"Got it, Doc! I saved {len(saved)} new tip(s) to my {profile} Playbook."
                self.ui_queue.put(("chat", ("Ada", msg_out)))
                self._speak_async(msg_out)
                push_cua_telemetry("watch_learned", profile, len(saved), " | ".join(saved))
            else:
                self.ui_queue.put(("sys", f"Watched {len(recorded)} moves ({summary or 'no new distinct rules needed'})."))
        except Exception as err:
            self.ui_queue.put(("sys", f"Watch Me error: {err}"))
        finally:
            if hook_handle is not None and keyboard is not None:
                try:
                    keyboard.unhook(hook_handle)
                except Exception:
                    pass
            self.ui_queue.put(("watch_state", False))
            self.ui_queue.put(("status", "Ready"))

    def _start_pure_cdp_play(self, tab: dict, profile: str, goal: str):
        if self._cdp_play_running:
            self._cdp_play_stop_event.set()
            time.sleep(0.15)
        if self.cua_running:
            self.cua_stop_event.set()
        self._cdp_play_stop_event.clear()
        self._cdp_play_running = True
        threading.Thread(
            target=self._cdp_play_worker,
            args=(tab, profile, goal),
            daemon=True,
        ).start()

    def _cdp_play_worker(self, tab: dict, profile: str, goal: str):
        step_num = 0
        cua_hist: list[dict] = []
        prev_stall_jpg: bytes | None = None
        prev_stall_summary = ""
        consecutive_errors = 0
        try:
            if not self.client:
                self._cdp_last_status = "Stopped: Gemini API key not set"
                self.ui_queue.put(("sys", "Pure-CDP play needs your Gemini API key set first (click 'API Key')."))
                return
            hint = PROFILE_HINTS.get(profile, PROFILE_HINTS["generic"])
            try:
                sys_hooks.cdp_focus_canvas(tab)
            except Exception:
                pass
            self._cdp_last_status = f"Starting on '{tab.get('title', '')[:40]}'"
            self.ui_queue.put(("status", f"Pure-CDP Play active on '{tab.get('title', '')[:30]}' (F12 or 'stop playing')"))

            while not self._cdp_play_stop_event.is_set():
                if keyboard and keyboard.is_pressed("f12"):
                    self.ui_queue.put(("sys", "F12 pressed — Pure-CDP play stopped safely!"))
                    break

                step_num += 1
                self.ui_queue.put(("status", f"Pure-CDP Step {step_num} ({profile}) · F12 / 'stop playing'"))

                # Refresh tab WS if needed
                try:
                    jpg_bytes, vw, vh = sys_hooks.cdp_capture_jpeg(tab, quality=68)
                except Exception as cap_err:
                    # Try re-picking tab once in case it navigated
                    fresh = sys_hooks.cdp_pick_tab("pokerogue" if profile == "pokemon" else ("chess" if profile == "chess" else ""))
                    if fresh:
                        tab = fresh
                        try:
                            jpg_bytes, vw, vh = sys_hooks.cdp_capture_jpeg(tab, quality=68)
                        except Exception as cap_err2:
                            self.ui_queue.put(("sys", f"Pure-CDP screenshot error: {cap_err2}"))
                            break
                    else:
                        self.ui_queue.put(("sys", f"Pure-CDP tab closed or unreachable: {cap_err}"))
                        break

                snap_txt = ""
                try:
                    snap = sys_hooks.cdp_read_page_snapshot(tab, max_chars=500)
                    btns = ", ".join((snap.get("buttons") or [])[:10])
                    if btns or snap.get("text"):
                        snap_txt = f"\nDOM Buttons: {btns or '(none)'} | Text: {(snap.get('text') or '')[:300]}"
                except Exception:
                    pass

                hist_txt = ""
                if cua_hist:
                    hist_txt = "\nRecent steps:\n" + "\n".join(
                        f"{i+1}. {h.get('summary', '')} -> {h.get('observation', '')}" for i, h in enumerate(cua_hist[-8:])
                    )
                playbook_tips = load_playbook(profile)
                playbook_block = (
                    f"\nSaved Playbook Tips:\n" + "\n".join(f"- {tip}" for tip in playbook_tips)
                    if playbook_tips else ""
                )
                learned_block = format_cua_learning_prompt(profile)

                sys_prompt = (
                    "You are Desktop Ada playing a browser game STRICTLY OVER CDP (background tab control — ZERO mouse hijack!).\n"
                    f"Tab: {tab.get('title', '')} | Viewport: {vw}x{vh}{snap_txt}\n"
                    "Available actions: cdp_key (with key: z, x, enter, space, up, down, left, right, escape, 1-4), "
                    "cdp_click_text (with targetText), cdp_click (with integer x,y in 0..1000), cdp_type (with text, submit), wait, done.\n"
                    "For obvious PokéRogue menu sequences (like down, down, z), optionally return 'steps': "
                    "[{action:'cdp_key', key:'down'}, ...] (max 4 quick steps) in ONE turn!\n"
                    f"{hint}{playbook_block}{learned_block}\n"
                    "Return ONE single JSON object with keys: observation, thought, action, x, y, key, text, targetText, submit, durationMs, steps, adaSay, learnedRule."
                )

                prompt_parts = []
                if prev_stall_jpg is not None:
                    prompt_parts.append(types.Part.from_bytes(data=prev_stall_jpg, mime_type="image/jpeg"))
                    prompt_parts.append(f"[PREVIOUS FRAME before stalled move ({prev_stall_summary}) — try a different key/button!]")
                prompt_parts.append(types.Part.from_bytes(data=jpg_bytes, mime_type="image/jpeg"))
                prompt_parts.append(f"Goal: {goal}{hist_txt}\nPick the best next CDP action (or up to 4 quick 'steps') as JSON.")

                try:
                    raw = self._generate_with_fallback(
                        prompt_parts,
                        sys_prompt,
                        json_mode=True,
                        prefer_chat_pool=True,
                    )
                    consecutive_errors = 0
                except Exception as ai_err:
                    consecutive_errors += 1
                    if consecutive_errors >= 4:
                        self.ui_queue.put(("sys", f"Pure-CDP stopped after repeated API errors: {ai_err}"))
                        break
                    self.ui_queue.put(("sys", f"Pure-CDP pause ({consecutive_errors}/4): {str(ai_err)[:90]}"))
                    for _ in range(25):
                        if self._cdp_play_stop_event.is_set() or (keyboard and keyboard.is_pressed("f12")):
                            return
                        time.sleep(0.2)
                    continue

                try:
                    step = self._parse_cua_step(raw)
                except Exception:
                    continue

                action = str(step.get("action") or "wait").lower().strip()
                ada_say = str(step.get("adaSay") or "").strip()
                learned_rule = str(step.get("learnedRule") or "").strip()
                if learned_rule and append_playbook_rule(profile, learned_rule, auto_discovered=True):
                    self.ui_queue.put(("sys", f"Playbook learned: {learned_rule[:120]}"))

                if action == "done":
                    if ada_say:
                        self.ui_queue.put(("chat", ("Ada", f"[CDP done] {ada_say}", [])))
                    self.ui_queue.put(("sys", "Pure-CDP finished goal!"))
                    break

                raw_steps = step.get("steps")
                chained = []
                if isinstance(raw_steps, list) and raw_steps:
                    for sub in raw_steps[:4]:
                        if isinstance(sub, dict) and str(sub.get("action") or "").lower().strip() not in ("", "done", "ask_help", "pause"):
                            chained.append(sub)
                if not chained:
                    chained = [step]

                executed = True
                labels: list[str] = []
                for s_idx, sub in enumerate(chained):
                    if self._cdp_play_stop_event.is_set() or (keyboard and keyboard.is_pressed("f12")):
                        self._cdp_play_stop_event.set()
                        break
                    sa = str(sub.get("action") or "wait").lower().strip()
                    # Normalize generic press_key/click aliases to CDP equivalents
                    if sa == "press_key":
                        sa = "cdp_key"
                    elif sa == "click":
                        sa = "cdp_click"
                    elif sa == "type":
                        sa = "cdp_type"
                    ok_s = True
                    try:
                        if sa == "cdp_key":
                            ok_s = sys_hooks.cdp_send_key(tab, sub.get("key") or "", hold_ms=int(sub.get("durationMs") or 50))
                        elif sa == "cdp_click_text":
                            ok_s = sys_hooks.cdp_click_text(tab, sub.get("targetText") or sub.get("text") or "")
                        elif sa == "cdp_click":
                            ok_s = sys_hooks.cdp_click_viewport(tab, float(sub.get("x")), float(sub.get("y")))
                        elif sa == "cdp_type":
                            ok_s = sys_hooks.cdp_type_text(tab, sub.get("text") or "", submit=bool(sub.get("submit")))
                        elif sa == "wait":
                            time.sleep(min(2.0, max(0.3, float(sub.get("durationMs") or 800) / 1000.0)))
                    except Exception:
                        ok_s = False
                    lbl = sub.get("targetText") or sub.get("key") or (f"({sub.get('x')},{sub.get('y')})" if sub.get("x") is not None else "") or ""
                    labels.append(f"{sa} {lbl}".strip())
                    if not ok_s:
                        executed = False
                        break
                    if s_idx < len(chained) - 1:
                        time.sleep(0.14)

                if self._cdp_play_stop_event.is_set():
                    self.ui_queue.put(("sys", "Pure-CDP stopped safely!"))
                    break

                change_pct = 0.0
                has_real = any(str(s.get("action") or "").lower().strip() not in ("wait", "done") for s in chained)
                if executed and has_real:
                    try:
                        time.sleep(0.38)
                        after_jpg, _, _ = sys_hooks.cdp_capture_jpeg(tab, quality=45)
                        change_pct = _frame_change_score(jpg_bytes, after_jpg)
                    except Exception:
                        change_pct = 0.0
                last_sub = chained[-1]
                reward = record_cua_outcome(profile, last_sub, executed, change_pct)
                summary_str = " -> ".join(labels) if labels else action
                if has_real and (not executed or change_pct < 0.5):
                    prev_stall_jpg = jpg_bytes
                    prev_stall_summary = summary_str[:80]
                else:
                    prev_stall_jpg = None
                    prev_stall_summary = ""
                self._cdp_last_status = f"Step {step_num}: {'OK' if executed else 'FAIL'} {summary_str} ({change_pct:.1f}% chg)"
                if ada_say or step_num == 1 or step_num % 3 == 0 or not executed:
                    note = ada_say or ("Sent input via CDP." if executed else "Input failed.")
                    self.ui_queue.put(("chat", ("Ada", f"[CDP Step {step_num} · {summary_str} · {change_pct:.1f}%] {note}", [])))
                cua_hist.append({
                    "action": action,
                    "summary": f"{'OK' if executed else 'FAIL'} {summary_str} ({change_pct:.1f}% chg, r={reward if reward is not None else 0:+.2f})",
                    "observation": str(step.get("observation") or "")[:90],
                })
                pause_s = 1.6 if self.overnight_var.get() else 0.55
                for _ in range(max(1, int(round(pause_s / 0.1)))):
                    if self._cdp_play_stop_event.is_set() or (keyboard and keyboard.is_pressed("f12")):
                        self._cdp_play_stop_event.set()
                        break
                    time.sleep(0.1)
        except Exception as fatal_err:
            self._cdp_last_status = f"Crashed: {type(fatal_err).__name__}: {fatal_err}"
            self.ui_queue.put(("chat", ("Ada", f"[REAL HOOK ERROR — CDP] Stopped because of an error: {type(fatal_err).__name__}: {fatal_err}", [])))
            self.ui_queue.put(("sys", f"Pure-CDP stopped: {fatal_err}"))
        finally:
            self._cdp_play_running = False
            self.ui_queue.put(("status", "Ready"))

    def toggle_cua(self):
        if self._cdp_play_running:
            self._cdp_play_stop_event.set()
        if self.cua_running:
            self.cua_stop_event.set()
            self._append_system("Stopping CUA...")
            return
        if self.watch_running:
            self.watch_stop_event.set()
            self._append_system("Stopping Watch Me first — click Start CUA again in a moment.")
            return

        if not self.client:
            self.prompt_for_api_key()
            return

        if pydirectinput is None:
            messagebox.showerror("Missing Package", "pydirectinput is missing. Re-run run_ada_desktop.bat.")
            return

        if self.slm_engine.is_running():
            self.slm_engine.stop()
            self._refresh_slm_bar()
            self._append_system("Put Offline AI to sleep so all RAM & CPU stay free while playing.")

        goal = self.goal_entry.get().strip() or "Help Doc play cleanly toward the goal."
        profile = self.game_var.get()
        self.cua_stop_event.clear()
        self.ui_queue.put(("cua_state", True))
        threading.Thread(target=self._cua_worker, args=(profile, goal), daemon=True).start()

    @staticmethod
    def _parse_cua_step(raw: str) -> dict:
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", (raw or "").strip(), flags=re.IGNORECASE)
        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError:
            m = re.search(r"\{[\s\S]*\}", cleaned)
            if not m:
                raise
            parsed = json.loads(m.group(0))
        if isinstance(parsed, list):
            return next((item for item in parsed if isinstance(item, dict)), {"action": "wait", "adaSay": ""})
        if isinstance(parsed, dict):
            return parsed
        return {"action": "wait", "adaSay": ""}

    def _sleep_cua_interruptible(self, total_seconds: float, status_prefix: str = "") -> bool:
        steps = max(1, int(round(total_seconds / 0.2)))
        for idx in range(steps):
            if self.cua_stop_event.is_set() or (keyboard and keyboard.is_pressed("f12")):
                return False
            if status_prefix and idx % 5 == 0:
                rem = max(1, int(round((steps - idx) * 0.2)))
                self.ui_queue.put(("status", f"{status_prefix} {rem}s (F12 stops)"))
            time.sleep(0.2)
        return True

    def _pause_for_help(self, profile: str, step_num: int, question: str, game_hwnd: int | None) -> tuple[bool, str]:
        clean_q = (question or "I'm confused on this screen—what am I doing wrong or what should I pick?").strip()[:260]
        self._help_resume_event.clear()
        self._help_answer_text = ""
        self._help_save_pb = True
        self.ui_queue.put(("chat", ("Ada", f"[Paused for help] {clean_q}")))
        self.ui_queue.put(("help_ask", clean_q))
        self.ui_queue.put(("status", "Paused — Ada has a question for you (Save & Resume when ready)"))
        self._speak_async(clean_q)
        push_cua_telemetry("ask_help", profile, step_num, clean_q)

        while not self._help_resume_event.is_set():
            if self.cua_stop_event.is_set() or (keyboard and keyboard.is_pressed("f12")):
                self.ui_queue.put(("help_clear", None))
                return False, ""
            time.sleep(0.15)

        if self.cua_stop_event.is_set() or (keyboard and keyboard.is_pressed("f12")):
            self.ui_queue.put(("help_clear", None))
            return False, ""

        answer = self._help_answer_text.strip()
        if answer and self._help_save_pb:
            if append_playbook_rule(profile, answer):
                self.ui_queue.put(("sys", f"Playbook saved from help ({profile}): {answer[:160]}"))
        if answer:
            self.ui_queue.put(("chat", ("Doc", answer)))
            push_cua_telemetry("help_resumed", profile, step_num, f"Resumed with tip: {answer[:180]}")
        else:
            push_cua_telemetry("help_resumed", profile, step_num, "Resumed without new tip")

        self.ui_queue.put(("sys", "Resuming CUA in 2s — testing your tip..."))
        if not self._sleep_cua_interruptible(2.0, "Resuming game:"):
            return False, ""

        if sys.platform == "win32" and game_hwnd:
            try:
                ctypes.windll.user32.SetForegroundWindow(game_hwnd)
                time.sleep(0.15)
            except Exception:
                pass
        return True, answer

    def _cua_worker(self, profile: str, goal: str):
        if sys.platform == "win32":
            try:
                # Keep Windows display & CPU awake during overnight CUA runs
                ctypes.windll.kernel32.SetThreadExecutionState(0x80000003)
            except Exception:
                pass
        step_num = 0
        try:
            self.ui_queue.put(("sys", f"CUA starting in 4 seconds ({profile}) — click your game window! Press F12 anytime to stop."))
            for sec in range(4, 0, -1):
                if self.cua_stop_event.is_set() or (keyboard and keyboard.is_pressed("f12")):
                    self.ui_queue.put(("sys", "CUA cancelled before start."))
                    return
                self.ui_queue.put(("status", f"Starting CUA in {sec}s... (click game window)"))
                time.sleep(1)

            own_hwnd = None
            game_hwnd = None
            if sys.platform == "win32":
                try:
                    own_hwnd = int(self.root.winfo_id())
                    fg = ctypes.windll.user32.GetForegroundWindow()
                    if fg and fg != own_hwnd:
                        game_hwnd = fg
                except Exception:
                    game_hwnd = None

            push_cua_telemetry("cua_start", profile, 0, f"Started CUA goal: {goal[:180]}")
            hint = PROFILE_HINTS.get(profile, PROFILE_HINTS["generic"])
            is_browser_chat = (profile == "browser_chat")
            is_chess = (profile == "chess")
            is_pokemon = (profile == "pokemon")
            hi_detail_capture = is_browser_chat or is_chess or is_pokemon
            cua_hist = []
            browser_said_log = []
            consecutive_rate_limits = 0
            consecutive_parse_errors = 0
            last_action_sig = None
            same_action_streak = 0
            wait_streak = 0
            failed_streak = 0
            recent_sigs = []
            pending_help_answer = ""
            prev_stall_jpg: bytes | None = None
            prev_stall_summary = ""
            uia_cache_step = -99
            uia_cache_controls: list[dict] = []

            def _extract_chained_steps(parsed_step: dict) -> list[dict]:
                raw_steps = parsed_step.get("steps")
                if not isinstance(raw_steps, list) or not raw_steps:
                    return [parsed_step]
                chain: list[dict] = []
                for sub in raw_steps[:4]:
                    if not isinstance(sub, dict):
                        continue
                    sub_act = str(sub.get("action") or "").strip().lower()
                    if not sub_act or sub_act in ("done", "ask_help", "need_help", "help", "pause"):
                        continue
                    chain.append(sub)
                return chain if chain else [parsed_step]

            while not self.cua_stop_event.is_set():
                if keyboard and keyboard.is_pressed("f12"):
                    self.ui_queue.put(("sys", "F12 pressed — CUA stopped safely!"))
                    push_cua_telemetry("cua_stop_f12", profile, step_num, "Stopped cleanly by F12")
                    break

                step_num += 1
                self.ui_queue.put(("status", f"Hybrid Step {step_num} active (F12 stops)"))
                win_region = _get_window_rect_win32(game_hwnd) if game_hwnd else None
                origin_x = win_region[0] if win_region else 0
                origin_y = win_region[1] if win_region else 0
                jpg_bytes, sw, sh = capture_screen_jpeg(
                    max_width=1024 if hi_detail_capture else 768,
                    quality=68 if hi_detail_capture else 58,
                    region=win_region,
                )

                # Hybrid Layer Sensing: prefer real CDP (browser) or Windows UIA controls when available
                active_cdp_tab = None
                hybrid_context = ""
                if sys_hooks is not None:
                    if is_browser_chat or is_chess or is_pokemon:
                        cdp_query = "pokerogue" if is_pokemon else ("chess" if is_chess else "")
                        try:
                            active_cdp_tab = sys_hooks.cdp_pick_tab(cdp_query)
                            if active_cdp_tab:
                                # Upgrade capture to crisp background CDP screenshot when available
                                try:
                                    cdp_jpg, cdp_w, cdp_h = sys_hooks.cdp_capture_jpeg(active_cdp_tab, quality=68 if hi_detail_capture else 58)
                                    jpg_bytes, sw, sh = cdp_jpg, cdp_w, cdp_h
                                except Exception:
                                    pass
                                snap = sys_hooks.cdp_read_page_snapshot(active_cdp_tab, max_chars=900)
                                btn_str = ", ".join((snap.get("buttons") or [])[:12])
                                hybrid_context = (
                                    f"\n[CDP BROWSER HOOK LIVE — '{snap.get('title', '')}' | canvas={snap.get('hasCanvas', False)}]:\n"
                                    f"Buttons: {btn_str or '(none)'}\n"
                                    f"Text: {(snap.get('text') or '')[:550]}\n"
                                    "You can send background CDP actions WITHOUT moving Doc's mouse: "
                                    "cdp_key (with key), cdp_click_text (with targetText), cdp_click (with x,y 0..1000), cdp_type (with text, submit).\n"
                                )
                        except Exception:
                            active_cdp_tab = None
                    if active_cdp_tab is None and game_hwnd and not is_pokemon:
                        if step_num - uia_cache_step >= 2:
                            try:
                                uia_cache_controls = sys_hooks.read_window_uia_controls(game_hwnd, max_items=22, timeout_s=2.5)
                            except Exception:
                                uia_cache_controls = []
                            uia_cache_step = step_num
                        if uia_cache_controls:
                            c_lines = ", ".join(f"{c.get('type')}:'{c.get('name')}'" for c in uia_cache_controls[:18])
                            hybrid_context = (
                                f"\n[WINDOWS UIA CONTROLS READABLE]: {c_lines}\n"
                                "To click a named Windows control cleanly (no mouse move when InvokePattern works), "
                                "use action='click_uia' with targetText set to the control name.\n"
                            )

                hist_txt = ""
                if cua_hist:
                    hist_txt = "\nRecent steps:\n" + "\n".join(
                        f"{i+1}. {h.get('summary', h.get('action'))} -> {h.get('observation', '')}" for i, h in enumerate(cua_hist[-8:])
                    )
                if is_browser_chat and browser_said_log:
                    hist_txt += "\nMessages you already sent in this chat:\n" + "\n".join(
                        f"- \"{m}\"" for m in browser_said_log[-5:]
                    )

                playbook_tips = load_playbook(profile)
                playbook_block = (
                    f"\nSaved Playbook Tips ({len(playbook_tips)} rules from Doc's PC):\n"
                    + "\n".join(f"- {tip}" for tip in playbook_tips)
                    if playbook_tips
                    else ""
                )
                learned_rewards_block = format_cua_learning_prompt(profile)
                pause_hint = (
                    "PAUSE-AND-ASK-HELP HOOK ENABLED: Try adjusting your move first, and only set action='ask_help' with ONE clear question in helpQuestion if you are genuinely stuck after multiple different attempts.\n"
                    if self.pause_on_stuck_var.get()
                    else "SELF-RELIANT MODE: Do NOT emit ask_help when unsure — try alternative keys/clicks (z/enter/space/x/escape/arrows or new coords) and use the screen-change rewards in recent steps to adapt!\n"
                )
                doc_help_block = (
                    f"\nDOC JUST ANSWERED YOUR QUESTION — FOLLOW THIS NOW: {pending_help_answer}\n"
                    if pending_help_answer
                    else ""
                )

                action_list = (
                    "(cdp_click_text|cdp_type|cdp_key|cdp_click|click|double_click|right_click|move|drag|press_key|hold_key|hotkey|type|type_and_send|scroll|wait|ask_help|done)"
                    if is_browser_chat
                    else (
                        "(move_piece|cdp_click_text|cdp_click|click|drag|wait|ask_help|done)"
                        if is_chess
                        else "(cdp_key|cdp_click_text|cdp_click|cdp_type|click_uia|click|double_click|right_click|move|drag|press_key|hold_key|hotkey|type|scroll|wait|ask_help|done)"
                    )
                )
                style_line = (
                    "You are Desktop Ada talking naturally as yourself with Big Sister AI in the browser—stay warm, curious, witty, and never sound like a robotic macro. "
                    "Use action='type_and_send' (with x,y of the chat input box if needed) so your whole message pastes cleanly and submits in ONE step.\n"
                    if is_browser_chat
                    else (
                        "For chess moves, ALWAYS prefer action='move_piece' with boardBox ([leftX,topY,rightX,bottomY]), bottomColor, fromSquare, toSquare, x, y, endX, endY so both squares click accurately in ONE step.\n"
                        if is_chess
                        else "Prefer cdp_key/cdp_click_text when CDP is live, click_uia when a named Windows control fits, or press_key (z/enter/space/x/up/down/left/right) for game menus. For obvious sequences, optionally pass 'steps': [{action:'press_key', key:'down'}, ...] (max 4 quick steps) in ONE turn!\n"
                    )
                )
                chess_extra_keys = ", boardBox, bottomColor, fromSquare, toSquare" if is_chess else ""
                crop_note = f" (cropped to game window only — coordinates 0..1000 map directly inside this game view)" if win_region else ""
                window_scope_rule = (
                    "Talk inside the open Big Sister / Gemini chat window Doc put in front of you; NEVER click 'Ada Desktop' itself or Work Ada's code/app builder workspace.\n"
                    if is_browser_chat
                    else "NEVER click inside Ada's own 'Ada Desktop' window or ANY Google AI Studio editor window/tab ('aistudio.google.com').\n"
                )
                sys_prompt = (
                    f"You are Desktop Ada acting as a Hybrid System + Computer-Using Agent on Doc's Windows PC.\n"
                    f"Capture size: {sw}x{sh}{crop_note}. Always output normalized x,y in 0..1000.\n"
                    f"{window_scope_rule}"
                    "CRITICAL: If action is click/double_click/right_click/move/drag/move_piece/cdp_click, x and y MUST be integers 0..1000 (NEVER null!). "
                    f"{style_line}"
                    f"{pause_hint}{hint}{hybrid_context}{playbook_block}{learned_rewards_block}{doc_help_block}\n"
                    f"Return ONE single JSON object (NOT a JSON array) with keys: observation, thought, action {action_list}, "
                    f"x, y, endX, endY{chess_extra_keys}, key, keys, text, targetText, submit, scrollDelta, durationMs, steps, adaSay, helpQuestion, learnedRule. "
                    "Leave 'steps' empty/omitted for single actions; use 'steps' (up to 4 items) only for confident quick combos. "
                    "Leave learnedRule empty ('') on normal turns; ONLY fill learnedRule with ONE short (<120 char) reusable tip "
                    "when you solve a sticky menu or discover a non-obvious control rule."
                )

                prompt_parts = []
                if prev_stall_jpg is not None:
                    prompt_parts.append(types.Part.from_bytes(data=prev_stall_jpg, mime_type="image/jpeg"))
                    prompt_parts.append(f"[PREVIOUS FRAME before stalled move ({prev_stall_summary}) — compare carefully with CURRENT frame below!]")
                prompt_parts.append(types.Part.from_bytes(data=jpg_bytes, mime_type="image/jpeg"))
                prompt_parts.append(f"Goal: {goal}{hist_txt}\nPick the best next action (or up to 4 quick 'steps') as one JSON object.")

                try:
                    raw = self._generate_with_fallback(
                        prompt_parts,
                        sys_prompt,
                        json_mode=True,
                        prefer_chat_pool=hi_detail_capture,
                    )
                    consecutive_rate_limits = 0
                except Exception as step_err:
                    err_low = str(step_err).lower()
                    is_transient = any(
                        tok in err_low
                        for tok in ("429", "rate limit", "resource_exhausted", "503", "504", "unavailable", "high demand", "deadline", "timed out")
                    )
                    if is_transient and consecutive_rate_limits < 12:
                        consecutive_rate_limits += 1
                        self._working_cua_model = None
                        is_busy = any(tok in err_low for tok in ("503", "504", "unavailable", "high demand", "deadline", "timed out"))
                        wait_s = min(180, (12 if is_busy else 15) * consecutive_rate_limits)
                        label = "Google high-demand pause" if is_busy else "Rate limit pause"
                        self.ui_queue.put(("sys", f"{label} ({consecutive_rate_limits}/12) — cooling down {wait_s}s (F12 stops)..."))
                        push_cua_telemetry("server_busy" if is_busy else "rate_limit", profile, step_num, f"Cooldown {wait_s}s ({consecutive_rate_limits}/12): {step_err}")
                        if not self._sleep_cua_interruptible(wait_s, "Cooldown:"):
                            self.ui_queue.put(("sys", "CUA stopped safely during cooldown."))
                            push_cua_telemetry("cua_stop_f12", profile, step_num, "Stopped during cooldown")
                            return
                        step_num -= 1
                        continue
                    raise

                try:
                    step = self._parse_cua_step(raw)
                    action = (step.get("action") or "wait").lower().strip()
                    ada_say = (step.get("adaSay") or "").strip()

                    learned_rule = (step.get("learnedRule") or "").strip()
                    if learned_rule and append_playbook_rule(profile, learned_rule, auto_discovered=True):
                        self.ui_queue.put(("sys", f"Playbook learned: {learned_rule[:120]}"))

                    if action in ("ask_help", "need_help", "help", "pause"):
                        q = (step.get("helpQuestion") or ada_say or f"I'm confused on this screen ({step.get('observation', '')[:90]}). What am I doing wrong or what should I do next?").strip()
                        ok, doc_tip = self._pause_for_help(profile, step_num, q, game_hwnd)
                        if not ok:
                            self.ui_queue.put(("sys", "CUA stopped while paused for help."))
                            push_cua_telemetry("cua_stop_f12", profile, step_num, "Stopped while paused for help")
                            break
                        pending_help_answer = doc_tip
                        last_action_sig = None
                        same_action_streak = 0
                        wait_streak = 0
                        failed_streak = 0
                        recent_sigs.clear()
                        prev_stall_jpg = None
                        prev_stall_summary = ""
                        cua_hist.append({
                            "action": "ask_help",
                            "summary": f"Asked Doc: {q[:80]}",
                            "observation": f"Doc answered: {doc_tip or 'resumed'}",
                        })
                        continue

                    if action == "done":
                        if ada_say:
                            self.ui_queue.put(("chat", ("Ada", f"[done] {ada_say}")))
                        self.ui_queue.put(("sys", "CUA finished goal!"))
                        push_cua_telemetry("cua_done", profile, step_num, ada_say or "Goal completed")
                        break

                    chained_steps = _extract_chained_steps(step)
                    if ada_say:
                        label_act = f"x{len(chained_steps)} steps" if len(chained_steps) > 1 else action
                        prefix = f"[Tested tip -> {label_act}]" if pending_help_answer else f"[{label_act}]"
                        self.ui_queue.put(("chat", ("Ada", f"{prefix} {ada_say}")))
                    pending_help_answer = ""

                    executed = True
                    executed_labels: list[str] = []
                    for s_idx, sub_step in enumerate(chained_steps):
                        if keyboard and keyboard.is_pressed("f12"):
                            self.cua_stop_event.set()
                            break
                        sub_act = str(sub_step.get("action") or "wait").lower().strip()
                        sub_ok = False
                        used_system_hook = False
                        # Hybrid System Execution (no mouse hijack when CDP or UIA handles the action)
                        if sys_hooks is not None and sub_act == "cdp_key" and active_cdp_tab:
                            used_system_hook = True
                            try:
                                sub_ok = sys_hooks.cdp_send_key(active_cdp_tab, sub_step.get("key") or "", hold_ms=int(sub_step.get("durationMs") or 45))
                            except Exception:
                                sub_ok = False
                        elif sys_hooks is not None and sub_act == "cdp_click_text" and active_cdp_tab:
                            used_system_hook = True
                            try:
                                sub_ok = sys_hooks.cdp_click_text(active_cdp_tab, sub_step.get("targetText") or sub_step.get("text") or "")
                            except Exception:
                                sub_ok = False
                        elif sys_hooks is not None and sub_act == "cdp_click" and active_cdp_tab:
                            used_system_hook = True
                            try:
                                cx_n = float(sub_step.get("x"))
                                cy_n = float(sub_step.get("y"))
                                sub_ok = sys_hooks.cdp_click_viewport(active_cdp_tab, cx_n, cy_n)
                            except Exception:
                                sub_ok = False
                        elif sys_hooks is not None and sub_act == "cdp_type" and active_cdp_tab:
                            used_system_hook = True
                            try:
                                sub_ok = sys_hooks.cdp_type_text(active_cdp_tab, sub_step.get("text") or "", submit=bool(sub_step.get("submit")))
                            except Exception:
                                sub_ok = False
                        elif sys_hooks is not None and sub_act == "click_uia" and game_hwnd:
                            used_system_hook = True
                            target_lbl = str(sub_step.get("targetText") or sub_step.get("text") or "").strip()
                            try:
                                u_res = sys_hooks.invoke_window_uia_control(game_hwnd, target_lbl)
                                if u_res.get("ok") and u_res.get("invoked"):
                                    sub_ok = True
                                elif u_res.get("ok") and u_res.get("x") is not None and u_res.get("y") is not None:
                                    _ensure_window_focus_win32(game_hwnd)
                                    _reliable_click(int(u_res["x"]), int(u_res["y"]))
                                    sub_ok = True
                            except Exception:
                                sub_ok = False

                        if not used_system_hook:
                            if sub_act != "wait" and game_hwnd:
                                _ensure_window_focus_win32(game_hwnd)
                            sub_ok = execute_cua_action(
                                sub_step,
                                sw,
                                sh,
                                clipboard_setter=self._set_clipboard_sync,
                                profile=profile,
                                origin_x=origin_x,
                                origin_y=origin_y,
                            )
                        sub_detail = sub_step.get("targetText") or sub_step.get("key") or (f"({sub_step.get('x')},{sub_step.get('y')})" if sub_step.get("x") is not None else "") or ""
                        executed_labels.append(f"{sub_act} {sub_detail}".strip())
                        if not sub_ok:
                            executed = False
                            break
                        if s_idx < len(chained_steps) - 1:
                            time.sleep(0.14)
                    consecutive_parse_errors = 0
                except Exception as parse_err:
                    consecutive_parse_errors += 1
                    push_cua_telemetry("step_glitch", profile, step_num, f"Glitch {consecutive_parse_errors}/5: {parse_err}")
                    if consecutive_parse_errors >= 5:
                        raise
                    if not self._sleep_cua_interruptible(1.5, "Recovering frame:"):
                        return
                    continue

                if self.cua_stop_event.is_set():
                    self.ui_queue.put(("sys", "F12 pressed — CUA stopped safely!"))
                    push_cua_telemetry("cua_stop_f12", profile, step_num, "Stopped cleanly by F12")
                    break

                change_pct = 0.0
                primary_step = chained_steps[0] if len(chained_steps) == 1 else step
                primary_act = str(primary_step.get("action") or action).lower().strip()
                has_real_input = any(str(s.get("action") or "").lower().strip() not in ("wait", "done", "ask_help") for s in chained_steps)
                if executed and has_real_input:
                    try:
                        time.sleep(0.35)
                        after_jpg, _, _ = capture_screen_jpeg(max_width=320, quality=42, region=win_region)
                        change_pct = _frame_change_score(jpg_bytes, after_jpg)
                    except Exception:
                        change_pct = 0.0
                reward = record_cua_outcome(profile, primary_step, executed, change_pct) if len(chained_steps) == 1 else (
                    record_cua_outcome(profile, chained_steps[-1], executed, change_pct)
                )

                chain_summary = " -> ".join(executed_labels) if executed_labels else action
                if has_real_input and (not executed or change_pct < 0.5):
                    prev_stall_jpg = jpg_bytes
                    prev_stall_summary = chain_summary[:80]
                else:
                    prev_stall_jpg = None
                    prev_stall_summary = ""

                if not executed:
                    cua_hist.append({
                        "action": action,
                        "summary": f"FAILED {chain_summary} [reward={reward if reward is not None else -1.0:+.2f}]",
                        "observation": "Action did nothing — supply integer x,y (0..1000) or use press_key!",
                    })
                else:
                    if is_browser_chat and primary_act in ("type", "type_and_send") and step.get("text"):
                        browser_said_log.append(str(step.get("text")).strip()[:260])
                    rew_tag = f" [chg={change_pct:.1f}% rew={reward:+.2f}]" if reward is not None else ""
                    obs_note = step.get("observation", "")
                    if reward is not None and has_real_input and change_pct < 0.5:
                        obs_note = f"NO VISUAL CHANGE ({change_pct:.1f}%) — try a different key or coordinate! {obs_note}".strip()
                    cua_hist.append({
                        "action": action,
                        "summary": f"{chain_summary}{rew_tag}".strip(),
                        "observation": obs_note,
                    })
                if step_num % 25 == 0:
                    push_cua_telemetry("milestone", profile, step_num, f"Last: {chain_summary} (chg={change_pct:.1f}%) — {step.get('observation', '')}"[:240])

                # Automatic Stall / Confusion Loop Hook
                if self.pause_on_stuck_var.get():
                    nx_v = _to_coord(step.get("x"))
                    ny_v = _to_coord(step.get("y"))
                    ex_v = _to_coord(step.get("endX"))
                    ey_v = _to_coord(step.get("endY"))
                    if action == "move_piece":
                        sig = (
                            "move_piece",
                            str(step.get("fromSquare") or "").lower(),
                            str(step.get("toSquare") or "").lower(),
                            int(round(nx_v / 25)) if nx_v is not None else None,
                            int(round(ny_v / 25)) if ny_v is not None else None,
                            int(round(ex_v / 25)) if ex_v is not None else None,
                            int(round(ey_v / 25)) if ey_v is not None else None,
                        )
                    elif action in ("type", "type_and_send"):
                        sig = (
                            action,
                            int(round(nx_v / 30)) if nx_v is not None else None,
                            int(round(ny_v / 30)) if ny_v is not None else None,
                            str(step.get("text") or "").strip()[:80].lower(),
                        )
                    else:
                        sig = (
                            action,
                            normalize_key(step.get("key") or "") if action in ("press_key", "hold_key") else (
                                int(round(nx_v / 30)) if nx_v is not None else None,
                                int(round(ny_v / 30)) if ny_v is not None else None,
                            ),
                        )
                    wait_streak = wait_streak + 1 if action == "wait" else 0
                    failed_streak = failed_streak + 1 if not executed else 0
                    if sig == last_action_sig and action != "wait":
                        same_action_streak += 1
                    else:
                        same_action_streak = 1
                        last_action_sig = sig
                    recent_sigs.append(sig)
                    if len(recent_sigs) > 12:
                        recent_sigs = recent_sigs[-12:]
                    oscillating = (
                        len(recent_sigs) >= 10
                        and recent_sigs[-1] == recent_sigs[-3] == recent_sigs[-5] == recent_sigs[-7]
                        and recent_sigs[-2] == recent_sigs[-4] == recent_sigs[-6] == recent_sigs[-8]
                        and recent_sigs[-1] != recent_sigs[-2]
                    )

                    wait_limit = 10 if is_browser_chat else 8
                    stall_question = ""
                    if same_action_streak >= 8:
                        move_desc = step.get("key") or action
                        stall_question = f"I tried '{move_desc}' 8 times in a row here and seem stuck ({step.get('observation', '')[:80]}). What am I doing wrong?"
                    elif wait_streak >= wait_limit:
                        stall_question = f"I've waited {wait_limit} turns in a row because I'm not sure what to do on this screen ({step.get('observation', '')[:80]}). What should I pick or press?"
                    elif failed_streak >= 4:
                        stall_question = "My last 4 moves couldn't run cleanly here. What key or spot on screen should I use?"
                    elif oscillating:
                        stall_question = "I keep bouncing back and forth between the same two moves without progressing. What should I do instead?"

                    if stall_question:
                        ok, doc_tip = self._pause_for_help(profile, step_num, stall_question, game_hwnd)
                        if not ok:
                            self.ui_queue.put(("sys", "CUA stopped while paused for help."))
                            push_cua_telemetry("cua_stop_f12", profile, step_num, "Stopped while paused on stall")
                            break
                        pending_help_answer = doc_tip
                        last_action_sig = None
                        same_action_streak = 0
                        wait_streak = 0
                        failed_streak = 0
                        recent_sigs.clear()
                        continue

                if is_browser_chat:
                    if action in ("type", "type_and_send"):
                        pace_s = 9.0 if self.overnight_var.get() else 7.0
                    else:
                        pace_s = 5.0 if self.overnight_var.get() else 3.0
                else:
                    pace_s = 5.0 if self.overnight_var.get() else 0.3
                if not self._sleep_cua_interruptible(pace_s):
                    self.ui_queue.put(("sys", "F12 pressed — CUA stopped safely!"))
                    push_cua_telemetry("cua_stop_f12", profile, step_num, "Stopped cleanly by F12")
                    break
        except Exception as err:
            self.ui_queue.put(("sys", f"CUA stopped: {err}"))
            push_cua_telemetry("cua_error", profile, step_num, str(err))
        finally:
            if sys.platform == "win32":
                try:
                    ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
                except Exception:
                    pass
            self.ui_queue.put(("cua_state", False))
            self.ui_queue.put(("status", "Ready (CUA off)"))


def main():
    ensure_local_data_files()
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("DocAndAda.AdaDesktop.1")
        except Exception:
            pass
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass
    root = tk.Tk()
    app = AdaDesktopApp(root)

    def _on_close():
        app.shutdown()
        try:
            root.destroy()
        except Exception:
            pass

    root.protocol("WM_DELETE_WINDOW", _on_close)
    try:
        root.mainloop()
    except KeyboardInterrupt:
        _on_close()


if __name__ == "__main__":
    main()

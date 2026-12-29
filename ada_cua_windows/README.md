# Ada Desktop Companion (Zero WSL 2 · Zero Docker · Zero Cua.ai)

Chat with Ada right on your Windows desktop, let her see what's on your screen, optionally turn on voice or **CUA Game Hands** (*Command & Conquer: Tiberian Sun*, *Final Fantasy VII*, or *General*), and sync memories directly with **Work Ada** (AI Studio) and **Website Ada**.

## 3-Step Quick Start
1. Make sure **Python 3.10+** is installed on Windows (check *"Add Python to PATH"* during install).
2. Double-click **`run_ada_desktop.bat`**.
3. Paste your Gemini API key **once** when prompted (stored locally in `AdaData\config.json` inside your app folder and backed up in `%APPDATA%\AdaDesktop\`).

## Safety Controls
- **Chat & Watch Mode** is on by default — Ada never moves your mouse or presses keys unless you click **Start CUA** (or explicitly ask her in chat to focus a window / open a safe app).
- While CUA is active, press **`F12`** anytime (or slam the mouse to top-left corner `0,0`, or click **Stop**) to halt immediately.

## Hybrid System Layer (Zero Extra Installs)
Desktop Ada now uses **`ada_system_hooks.py`** alongside visual CUA:
- **Win32 (built in):** Ask in chat `"what windows are open"`, `"focus notepad"`, `"open calculator"`, `"read clipboard"`, or `"system status"`.
- **Windows UI Automation (built in):** Ask `"read buttons"` on any native Windows app; CUA can click named controls via `click_uia` (`InvokePattern`).
- **Chrome/Edge CDP (optional, localhost only):** To let Ada read and control browser tabs in the background without moving your mouse, launch Chrome/Edge once with:
  `chrome.exe --remote-debugging-port=9222 --user-data-dir="%LOCALAPPDATA%\AdaCDP"`
  *(Chrome requires a separate `--user-data-dir` folder for remote debugging, so it opens a fresh profile separate from your daily browser profile.)*
- **Visual CUA fallback:** Still handles canvas/retro games like PokéRogue battles automatically (with window cropping, auto-refocus, HD capture, multi-step chaining, and stall comparison).


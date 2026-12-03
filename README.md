# SnapShot

A lightweight Lightshot-style screenshot capture and annotation tool for Windows built with **Python**, **PySide6**, and **pynput**.

> **Backend Repository:** The Laravel upload server, share viewer, and admin panel live in **[SnapShot-Backend](https://github.com/masud5009/SnapShot-Backend)**. Follow the setup guide there to host your backend locally or on cPanel.

---

## Features

- **System tray app** with global `PrtScn` capture hotkey and single-instance guard (`QLockFile`)
- **Selection & editing**: drag to select, resize handles, move selection, undo (`Ctrl+Z`), and `Ctrl + Scroll` stroke/font sizing
- **Annotation tools**: Pen, Line, Arrow, Rectangle, Highlighter Marker, Color Picker, Text (supports Unicode / Bengali), and Move Drawings
- **Right-click context menu** after selecting: Upload, Copy (`Ctrl+C`), Save (`Ctrl+S`), Select new area, or Cancel (`Esc`)
- **Lightshot-style upload popup**: bottom-right progress card with **Cancel**, auto-copy share link, clickable URL, **Open**, and **Copy** buttons
- **Save formats**: PNG, JPEG, and BMP

---

## Connecting to Your Backend (Safe Configuration)

`DEFAULT_UPLOAD_URL` and `DEFAULT_API_KEY` in `uploader.py` are intentionally left empty (`""`) in this public repository so no private server URLs or upload keys are committed.

You have **two ways** to connect SnapShot to your [SnapShot-Backend](https://github.com/masud5009/SnapShot-Backend) server:

### Option A: Configure via `config.json` (Recommended for testing / local dev — no rebuild needed)

Create `%APPDATA%\SnapShot\config.json` (on Windows: `C:\Users\<YourName>\AppData\Roaming\SnapShot\config.json`):

- **For local Laragon (`snapshot.test`):**
  ```json
  {
    "upload_url": "http://snapshot.test/api/snapshot/upload",
    "api_key": ""
  }
  ```
- **For `php artisan serve` (`localhost`):**
  ```json
  {
    "upload_url": "http://127.0.0.1:8000/api/snapshot/upload",
    "api_key": ""
  }
  ```
- **For your live cPanel / production domain:**
  ```json
  {
    "upload_url": "https://your-domain.com/api/snapshot/upload",
    "api_key": "your-optional-snapshot-api-key"
  }
  ```

> If `SNAPSHOT_API_KEY` is set in your Laravel backend `.env`, put the exact same value in `api_key`.

### Option B: Bake the URL into your release `.exe` locally

Before building an installer for end users, open `uploader.py` locally and set:

```python
APP_VERSION = "1.0.0"
DEFAULT_UPLOAD_URL = "https://your-domain.com/api/snapshot/upload"
DEFAULT_API_KEY = ""  # optional; matches SNAPSHOT_API_KEY in Laravel .env
```

Then run `build.bat`. *(Avoid committing a private `DEFAULT_API_KEY` to a public fork.)*

---

## Development Setup

### Prerequisites
- Python 3.10+ (64-bit Windows)
- [Inno Setup 6 or 7](https://jrsoftware.org/isdl.php) (`ISCC.exe`) — required only to build the Windows installer

### Install & Run from Source

```bat
python -m venv venv
.\venv\Scripts\pip.exe install -r requirements.txt
.\venv\Scripts\python.exe snapshot.py
```

### Regenerate App Icon (Optional)

```bat
.\venv\Scripts\python.exe tools\make_icon.py
```

This generates multi-size `assets\app.ico` (`16, 24, 32, 48, 64, 128, 256` px) and `assets\app_preview.png`.

---

## Building the EXE & Installer

Double-click `build.bat` (or run it from Command Prompt / PowerShell):

```bat
build.bat
```

It automatically:
1. Closes any running `SnapShot.exe`
2. Activates `venv` and builds `dist\SnapShot\SnapShot.exe` using `snapshot.spec` (`onedir`, windowed, UPX disabled, trimmed Qt plugins)
3. Locates `ISCC.exe` and compiles `installer\snapshot.iss` into `installer\Output\SnapShot-Setup-<version>.exe`
4. Prints the installer's **SHA256** checksum

### Version Bump Checklist

When releasing a new version (e.g. `1.0.1`), update:
1. `uploader.py` -> `APP_VERSION`
2. `version_info.txt` -> `filevers`, `prodvers`, `FileVersion`, `ProductVersion`
3. `installer\snapshot.iss` -> `#define MyAppVersion` *(do **not** change `#define MyAppId` so upgrades overwrite cleanly)*
4. `build.bat` -> `SETUP_EXE` path

---

## Windows Notes

- **Windows 11 `PrtScn` conflict**: If pressing `PrtScn` also opens Windows Snipping Tool, disable it in **Settings > Accessibility > Keyboard > "Use the Print screen button to open screen capturing"**.
- **SmartScreen / Antivirus on unsigned builds**: Unsigned executables/installers may trigger Windows SmartScreen warnings until signed with a code-signing certificate (e.g. Azure Trusted Signing / OV / EV) or submitted for reputation review at [Microsoft Security Intelligence](https://www.microsoft.com/en-us/wdsi/filesubmission).

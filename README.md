<div align="center">

# SnapShot

**Fast, lightweight screenshot capture, annotation, and instant sharing for Windows.**

[![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011%20(x64)-0078D6?style=flat-square&logo=windows)](https://github.com/masud5009/SnapShot/releases)
[![Latest Release](https://img.shields.io/github/v/release/masud5009/SnapShot?style=flat-square&color=8a5fd5)](https://github.com/masud5009/SnapShot/releases/latest)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![UI](https://img.shields.io/badge/UI-PySide6%20(Qt6)-41CD52?style=flat-square&logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![Backend](https://img.shields.io/badge/Backend-SnapShot--Backend-FF2D20?style=flat-square&logo=laravel&logoColor=white)](https://github.com/masud5009/SnapShot-Backend)

[**Download Installer (v1.0.0)**](https://github.com/masud5009/SnapShot/releases/latest/download/SnapShot-Setup-1.0.0.exe) · [**All Releases**](https://github.com/masud5009/SnapShot/releases) · [**Backend Setup Guide**](https://github.com/masud5009/SnapShot-Backend)

</div>

---

## Download & Install (For End Users)

You do **not** need Python, Git, or any developer tools to use SnapShot.

1. Download the official Windows installer:
   - **[SnapShot-Setup-1.0.0.exe](https://github.com/masud5009/SnapShot/releases/latest/download/SnapShot-Setup-1.0.0.exe)** *(64-bit Windows · 17.33 MB)*
2. Run the installer and follow the setup wizard (optional Desktop shortcut & Start with Windows tasks included).
3. Press **`PrtScn`** anytime (or click the purple tray icon) to capture and annotate your screen.

<details>
<summary>Verify Installer Checksum (SHA-256) & Windows Notes</summary>

```powershell
Get-FileHash .\SnapShot-Setup-1.0.0.exe -Algorithm SHA256
```

- **Expected SHA-256 (`v1.0.0`)**: `8D3034122F5948E2EEEA3B581E9CC456623C3D87C3B4275F5EEB2873496DCF1D`
- **Windows 11 `PrtScn` conflict**: If pressing `PrtScn` also launches the built-in Windows Snipping Tool, disable it at **Settings → Accessibility → Keyboard → "Use the Print screen button to open screen capturing"**.
- **Windows SmartScreen**: This release is currently unsigned. If Windows shows *"Windows protected your PC"*, click **More info → Run anyway** (after verifying the SHA-256 above).

</details>

---

## Features & Shortcuts

- **Instant Region Capture**: Global `PrtScn` hotkey, system tray capture, drag-to-select, resize handles, and move selection.
- **Annotation Toolkit**: Freehand Pen, Line, Arrow, Rectangle, Highlighter Marker, Color Picker, Text (full Unicode / Bengali support), and Move Drawings.
- **Right-Click Context Menu**: Right-click after selecting an area for **Upload**, **Copy**, **Save...**, **Select new area**, or **Cancel**.
- **Lightshot-Style Upload Toast**: Bottom-right floating card with live progress, **Cancel** button, auto-copied share link, clickable URL, **Open**, and **Copy** button.
- **Single-Instance Guard**: Prevents duplicate background processes using `QLockFile` with automatic stale-lock recovery.

| Shortcut / Action | Behavior |
| :--- | :--- |
| `PrtScn` / Tray click | Open capture overlay |
| `Ctrl + Scroll` | Adjust stroke width and text font size (`1–24 px`) |
| `Ctrl + Z` | Undo last annotation |
| `Ctrl + C` | Copy annotated selection to clipboard |
| `Ctrl + S` | Save as PNG, JPEG, or BMP |
| `Right-Click` | Close overlay (before selection) / open action menu (after selection) |
| `Esc` | Cancel and close overlay |

---

## Connecting to Your Backend

By design, `DEFAULT_UPLOAD_URL` and `DEFAULT_API_KEY` in `uploader.py` are left empty (`""`) in this public repository so private server URLs and keys are never exposed.

To enable cloud uploads, deploy **[SnapShot-Backend](https://github.com/masud5009/SnapShot-Backend)** (locally or on cPanel) and configure the client using either option below:

### Option A: Configure Without Rebuilding (`config.json`)

Create `%APPDATA%\SnapShot\config.json` (`C:\Users\<YourName>\AppData\Roaming\SnapShot\config.json`):

```json
{
  "upload_url": "https://your-domain.com/api/snapshot/upload",
  "api_key": ""
}
```

<details>
<summary>Examples for Localhost / Laragon</summary>

- **Laragon (`snapshot.test`)**: `"upload_url": "http://snapshot.test/api/snapshot/upload"`
- **Artisan Serve (`localhost`)**: `"upload_url": "http://127.0.0.1:8000/api/snapshot/upload"`

If `SNAPSHOT_API_KEY` is configured in your Laravel `.env`, set the same value in `"api_key"`.

</details>

### Option B: Hardcode URL for Your Custom Release Build

Edit `uploader.py` locally before running `build.bat` *(avoid committing private `DEFAULT_API_KEY` values to a public fork)*:

```python
APP_VERSION = "1.0.0"
DEFAULT_UPLOAD_URL = "https://your-domain.com/api/snapshot/upload"
DEFAULT_API_KEY = ""
```

---

## Building from Source (For Developers)

### Prerequisites
- Python **3.10+** (Windows x64)
- [Inno Setup 6 or 7](https://jrsoftware.org/isdl.php) (`ISCC.exe`) — required only to compile the setup executable

### Setup & Run

```powershell
git clone https://github.com/masud5009/SnapShot.git
cd SnapShot

python -m venv venv
.\venv\Scripts\pip.exe install -r requirements.txt
.\venv\Scripts\python.exe snapshot.py
```

### Build `.exe` & Windows Installer

```bat
build.bat
```

Outputs:
- Portable folder: `dist\SnapShot\SnapShot.exe`
- Windows Installer: `installer\Output\SnapShot-Setup-<version>.exe` (with SHA-256 printed automatically)

### Project Structure

```text
SnapShot/
├── assets/
│   ├── app.ico                  # Multi-size Windows icon (16–256 px)
│   └── app_preview.png          # 256 px icon preview
├── installer/
│   └── snapshot.iss             # Inno Setup installer definition
├── tools/
│   └── make_icon.py             # Generates assets/app.ico via QPainter
├── build.bat                    # One-click venv + PyInstaller + ISCC build
├── requirements.txt             # Pinned Python dependencies
├── snapshot.py                  # Main desktop app (tray, overlay, tools, upload UI)
├── snapshot.spec                # PyInstaller onedir spec (trimmed Qt plugins)
├── uploader.py                  # Multipart HTTP/HTTPS upload client
└── version_info.txt             # Windows PE file version metadata
```

<details>
<summary>Release Version Bump Checklist</summary>

When releasing a new version, update all four places (keep `MyAppId` unchanged so in-place upgrades work):
1. `uploader.py` → `APP_VERSION`
2. `version_info.txt` → `filevers`, `prodvers`, `FileVersion`, `ProductVersion`
3. `installer\snapshot.iss` → `#define MyAppVersion` *(do **not** change `#define MyAppId`)*
4. `build.bat` → `SETUP_EXE`

</details>

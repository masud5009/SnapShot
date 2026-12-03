"""
Adds the Upload button to snapshot.py.

    python patch_upload.py            -> dry run: shows the diff, changes nothing
    python patch_upload.py --apply    -> applies it (keeps snapshot.py.bak_upload)

Needs uploader.py in the same folder as snapshot.py.
"""
import difflib
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "snapshot.py")

with open(TARGET, encoding="utf-8") as f:
    original = f.read()

if "import uploader" in original:
    print("snapshot.py already has the upload feature. Nothing to do.")
    sys.exit(0)
if not os.path.exists(os.path.join(HERE, "uploader.py")):
    sys.exit("uploader.py is missing next to snapshot.py.")

s = original


def rep(old, new):
    global s
    if s.count(old) != 1:
        sys.exit(f"Cannot patch safely: anchor not found exactly once:\n{old!r}\n"
                 f"(found {s.count(old)}). snapshot.py was changed in a way this patch "
                 "does not expect. Nothing was modified.")
    s = s.replace(old, new)


# 1. imports
rep("from pynput import keyboard\n",
    "from pynput import keyboard\n\n"
    "import threading\n"
    "from PySide6.QtCore import QBuffer, QIODevice\n"
    "from PySide6.QtWidgets import QMessageBox\n"
    "import uploader\n")

# 2. upload icon (arrow up over a tray)
rep('        elif name == "copy":\n', '''        elif name == "upload":
            p.drawLine(48, 60, 48, 22)
            p.drawLine(34, 36, 48, 22)
            p.drawLine(48, 22, 62, 36)
            tray = QPainterPath()
            tray.moveTo(22, 62)
            tray.lineTo(22, 76)
            tray.lineTo(74, 76)
            tray.lineTo(74, 62)
            p.drawPath(tray)
        elif name == "copy":
''')

# 3. overlay signal
rep("    finished = Signal()\n", "    finished = Signal()\n    upload_requested = Signal(QImage)\n")

# 4. toolbar button
rep('        make_btn("copy", "Copy (Ctrl+C)", self.copy_to_clipboard)\n',
    '        make_btn("upload", "Upload & copy link", self.upload_image)\n'
    '        make_btn("copy", "Copy (Ctrl+C)", self.copy_to_clipboard)\n')

# 5. overlay methods
rep("    def close_overlay(self):\n", '''    def upload_image(self):
        if not uploader.is_configured():
            self._show_upload_unavailable()
            return
        if self.text_edit.isVisible():
            self._commit_text()
        self.upload_requested.emit(self.render_result())
        self.close_overlay()

    def _show_upload_unavailable(self):
        box = QMessageBox(self)
        box.setWindowTitle("Upload")
        box.setIcon(QMessageBox.NoIcon)
        box.setText("Upload is coming soon")
        box.setInformativeText(
            "Cloud upload and share links aren't set up yet.\\n"
            "You can still Copy or Save your screenshot.")
        box.setStandardButtons(QMessageBox.Ok)
        box.setStyleSheet(
            "QMessageBox { background: #1f1f27; }"
            "QLabel { color: #eeeef6; font: 13px 'Segoe UI'; min-width: 280px; }"
            "QPushButton { background: #6a3fd0; color: white; border: none;"
            " border-radius: 8px; padding: 7px 22px; min-width: 70px; }"
            "QPushButton:hover { background: #7d52e3; }")
        box.exec()
        self.activateWindow()
        self.setFocus()

    def close_overlay(self):
''')

# 6. app: bridge class
rep("class App:\n", '''class UploadBridge(QObject):
    done = Signal(str)
    failed = Signal(str)


class App:
''')
rep("        self.bridge.triggered.connect(self.capture)\n",
    "        self.bridge.triggered.connect(self.capture)\n"
    "        self.up_bridge = UploadBridge()\n"
    "        self.up_bridge.done.connect(self._upload_done)\n"
    "        self.up_bridge.failed.connect(self._upload_failed)\n")
rep("        self.overlay.finished.connect(self._overlay_done)\n",
    "        self.overlay.finished.connect(self._overlay_done)\n"
    "        self.overlay.upload_requested.connect(self.start_upload)\n")
rep("    def _overlay_done(self):\n", '''    def start_upload(self, img):
        buf = QBuffer()
        buf.open(QIODevice.WriteOnly)
        img.save(buf, "PNG")
        data = bytes(buf.data())
        self.tray.showMessage("SnapShot", "Uploading...", QSystemTrayIcon.Information, 1500)

        def worker():
            try:
                self.up_bridge.done.emit(uploader.upload_png(data))
            except uploader.UploadError as e:
                self.up_bridge.failed.emit(str(e))
            except Exception:
                self.up_bridge.failed.emit("Upload failed. Please try again.")

        threading.Thread(target=worker, daemon=True).start()

    def _upload_done(self, link):
        QApplication.clipboard().setText(link)
        self.tray.showMessage("Link copied", link, QSystemTrayIcon.Information, 4000)

    def _upload_failed(self, msg):
        self.tray.showMessage("Upload failed", msg, QSystemTrayIcon.Warning, 5000)

    def _overlay_done(self):
''')

diff = "".join(difflib.unified_diff(original.splitlines(True), s.splitlines(True),
                                    "snapshot.py (before)", "snapshot.py (after)", n=2))
if "--apply" not in sys.argv:
    print(diff)
    print("\nDRY RUN: nothing changed. Run again with --apply to apply.")
else:
    shutil.copy(TARGET, TARGET + ".bak_upload")
    with open(TARGET, "w", encoding="utf-8") as f:
        f.write(s)
    print("Applied. Backup saved as snapshot.py.bak_upload")

"""
SnapShot - a Lightshot-style screen capture tool for Windows.

Run:    python snapshot.py
Build:  pyinstaller --noconsole --onefile --name SnapShot snapshot.py

Usage:  Press PrtScn (or tray icon -> Capture), drag to select an area,
        annotate, then Copy / Save. Esc or right-click cancels.
"""
import sys
import math
import datetime
import os

from PySide6.QtCore import (Qt, QRect, QPoint, QPointF, QSize, QTimer, Signal,
                            QObject, QStandardPaths, QDir, QLockFile, QUrl)
from PySide6.QtGui import (QPainter, QColor, QPen, QPixmap, QImage, QPolygon,
                           QIcon, QFont, QAction, QBrush, QPainterPath, QFontMetrics,
                           QDesktopServices)
from PySide6.QtWidgets import (QApplication, QWidget, QHBoxLayout, QVBoxLayout,
                               QToolButton, QLineEdit, QFileDialog, QSystemTrayIcon,
                               QMenu, QColorDialog, QFrame, QLabel, QPushButton,
                               QProgressBar, QGraphicsDropShadowEffect)
from pynput import keyboard

import threading
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtWidgets import QMessageBox
import uploader

HANDLE = 6          # resize handle half-size (px)
MIN_SEL = 5         # minimum selection size (px)

TOOLBAR_QSS = """
QFrame#bar { background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                 stop:0 #2c2c36, stop:1 #1b1b22);
             border: 1px solid #44445a; border-radius: 14px; }
QFrame#sep { background: #44445a; border: none; }
QToolButton { background: transparent; border: none; border-radius: 9px; }
QToolButton:hover { background: rgba(255, 255, 255, 26); }
QToolButton:pressed { background: rgba(255, 255, 255, 46); }
QToolButton:checked { background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                         stop:0 #9366f7, stop:1 #6a3fd0); }
QLabel#w { color: #b9b9cf; font: 600 11px 'Segoe UI'; padding: 0 6px; min-width: 34px; }
QToolTip { background: #1b1b22; color: #eeeef6; border: 1px solid #44445a;
           padding: 4px 8px; }
"""


def make_icon(name, accent=None):
    """Crisp vector-style icons drawn with QPainter (no emoji / text)."""
    def render(col):
        S = 96
        pm = QPixmap(S, S)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(col, 6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        P = QPoint

        if name == "pen":
            p.drawPolygon(QPolygon([P(18, 78), P(24, 58), P(58, 24), P(72, 38), P(38, 72)]))
            p.drawLine(QPointF(49.5, 32.5), QPointF(63.5, 46.5))
        elif name == "line":
            p.drawLine(24, 72, 72, 24)
            p.setBrush(col)
            p.drawEllipse(QPointF(24, 72), 6, 6)
            p.drawEllipse(QPointF(72, 24), 6, 6)
        elif name == "arrow":
            p.drawLine(22, 74, 70, 26)
            p.drawLine(70, 26, 70, 50)
            p.drawLine(70, 26, 46, 26)
        elif name == "rect":
            p.drawRoundedRect(20, 24, 56, 48, 9, 9)
        elif name == "marker":
            p.drawPolygon(QPolygon([P(36, 54), P(58, 32), P(70, 44), P(48, 66)]))
            p.drawLine(36, 54, 26, 66)
            p.drawLine(26, 66, 48, 66)
            p.setPen(QPen(QColor(255, 214, 10, 230), 9, Qt.SolidLine, Qt.FlatCap))
            p.drawLine(22, 82, 56, 82)
        elif name == "text":
            p.drawLine(24, 26, 72, 26)
            p.drawLine(48, 26, 48, 72)
            p.drawLine(38, 72, 58, 72)
        elif name == "color":
            c = accent or QColor("#ff2d2d")
            p.setPen(QPen(col, 5))
            p.drawEllipse(QPointF(48, 48), 33, 33)
            p.setPen(Qt.NoPen)
            p.setBrush(c)
            p.drawEllipse(QPointF(48, 48), 22, 22)
        elif name == "undo":
            p.drawLine(34, 30, 22, 42)
            p.drawLine(22, 42, 34, 54)
            path = QPainterPath()
            path.moveTo(22, 42)
            path.lineTo(54, 42)
            path.cubicTo(78, 42, 78, 74, 54, 74)
            path.lineTo(36, 74)
            p.drawPath(path)
        elif name == "move":
            p.drawLine(48, 20, 48, 76)
            p.drawLine(20, 48, 76, 48)
            p.drawPolyline(QPolygon([P(40, 28), P(48, 20), P(56, 28)]))
            p.drawPolyline(QPolygon([P(40, 68), P(48, 76), P(56, 68)]))
            p.drawPolyline(QPolygon([P(28, 40), P(20, 48), P(28, 56)]))
            p.drawPolyline(QPolygon([P(68, 40), P(76, 48), P(68, 56)]))
        elif name == "upload":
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
            back = QPainterPath()
            back.moveTo(34, 64)
            back.lineTo(22, 64)
            back.lineTo(22, 20)
            back.lineTo(62, 20)
            back.lineTo(62, 34)
            p.drawPath(back)
            p.drawRoundedRect(34, 34, 40, 44, 8, 8)
        elif name == "save":
            p.drawLine(48, 20, 48, 56)
            p.drawLine(34, 44, 48, 58)
            p.drawLine(48, 58, 62, 44)
            tray = QPainterPath()
            tray.moveTo(22, 62)
            tray.lineTo(22, 76)
            tray.lineTo(74, 76)
            tray.lineTo(74, 62)
            p.drawPath(tray)
        elif name == "close":
            p.drawLine(28, 28, 68, 68)
            p.drawLine(68, 28, 28, 68)
        p.end()
        return pm

    icon = QIcon()
    normal, bright = render(QColor("#c6c6d8")), render(QColor("#ffffff"))
    icon.addPixmap(normal, QIcon.Normal, QIcon.Off)
    icon.addPixmap(bright, QIcon.Active, QIcon.Off)
    icon.addPixmap(bright, QIcon.Normal, QIcon.On)
    icon.addPixmap(bright, QIcon.Active, QIcon.On)
    return icon


# --------------------------------------------------------------------------
# Drawing helpers
# --------------------------------------------------------------------------
def draw_annotation(p: QPainter, a: dict):
    tool, color, w = a["tool"], QColor(a["color"]), a["width"]
    if tool == "marker":
        c = QColor(color)
        c.setAlpha(110)
        pen = QPen(c, w * 4 + 4, Qt.SolidLine, Qt.FlatCap, Qt.RoundJoin)
    else:
        pen = QPen(color, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)

    if tool in ("pen", "marker"):
        pts = a["points"]
        if len(pts) == 1:
            p.drawPoint(pts[0])
        else:
            p.drawPolyline(QPolygon(pts))
    elif tool == "line":
        p.drawLine(a["p1"], a["p2"])
    elif tool == "arrow":
        p1, p2 = a["p1"], a["p2"]
        p.drawLine(p1, p2)
        ang = math.atan2(p2.y() - p1.y(), p2.x() - p1.x())
        size = 12 + w * 2
        for d in (math.radians(155), math.radians(-155)):
            tip = QPoint(int(p2.x() + size * math.cos(ang + d)),
                         int(p2.y() + size * math.sin(ang + d)))
            p.drawLine(p2, tip)
    elif tool == "rect":
        p.drawRect(QRect(a["p1"], a["p2"]).normalized())
    elif tool == "text":
        f = QFont("Segoe UI", 8 + w * 2)
        p.setFont(f)
        p.setPen(color)
        p.drawText(a["p1"] + QPoint(0, p.fontMetrics().ascent()), a["text"])


# --------------------------------------------------------------------------
# Capture overlay
# --------------------------------------------------------------------------
class Overlay(QWidget):
    finished = Signal()
    upload_requested = Signal(QImage)

    def __init__(self, shot: QPixmap, geo: QRect):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setGeometry(geo)
        self.setMouseTracking(True)
        self.setCursor(Qt.CrossCursor)

        self.shot = shot
        self.sel = QRect()
        self.state = "idle"        # idle | selecting | selected
        self.mode = None           # None | move | resize | draw
        self.handle = None
        self.press_pos = QPoint()
        self.sel0 = QRect()

        self.tool = None
        self.color = QColor("#ff2d2d")
        self.pen_width = 3
        self.annots = []
        self.cur = None
        self.hover = None
        self.hot = None        # annotation under cursor (move tool)
        self.drag_i = None     # annotation being dragged
        self.last = QPoint()

        self.text_edit = QLineEdit(self)
        self.text_edit.hide()
        self.text_edit.returnPressed.connect(self._commit_text)
        self.text_pos = QPoint()

        self._build_toolbar()

    # ---------------- toolbar ----------------
    def _build_toolbar(self):
        self.bar = QFrame(self)
        self.bar.setObjectName("bar")
        self.bar.setStyleSheet(TOOLBAR_QSS)
        shadow = QGraphicsDropShadowEffect(self.bar)
        shadow.setBlurRadius(30)
        shadow.setOffset(0, 6)
        shadow.setColor(QColor(0, 0, 0, 180))
        self.bar.setGraphicsEffect(shadow)

        lay = QHBoxLayout(self.bar)
        lay.setContentsMargins(10, 7, 10, 7)
        lay.setSpacing(3)

        def sep():
            f = QFrame()
            f.setObjectName("sep")
            f.setFixedSize(1, 22)
            lay.addSpacing(5)
            lay.addWidget(f)
            lay.addSpacing(5)

        def make_btn(icon_name, tip, fn, checkable=False):
            b = QToolButton()
            b.setIcon(make_icon(icon_name))
            b.setIconSize(QSize(20, 20))
            b.setFixedSize(36, 36)
            b.setToolTip(tip)
            b.setCursor(Qt.PointingHandCursor)
            b.setCheckable(checkable)
            if checkable:
                b.clicked.connect(fn)
            else:
                b.clicked.connect(lambda checked=False, f=fn: f())
            lay.addWidget(b)
            return b

        self.tool_buttons = {}
        for name, tip in [("move", "Move drawings"), ("pen", "Pen"), ("line", "Line"), ("arrow", "Arrow"),
                          ("rect", "Rectangle"), ("marker", "Marker"), ("text", "Text")]:
            self.tool_buttons[name] = make_btn(
                name, tip, lambda checked, n=name: self._select_tool(n, checked), True)

        sep()
        self.color_btn = make_btn("color", "Color", self._pick_color)
        self._refresh_color_btn()
        self.width_label = QLabel(f"{self.pen_width} px")
        self.width_label.setObjectName("w")
        self.width_label.setToolTip("Ctrl + scroll to change size")
        lay.addWidget(self.width_label)
        sep()
        make_btn("undo", "Undo (Ctrl+Z)", self._undo)
        sep()
        make_btn("upload", "Upload & copy link", self.upload_image)
        make_btn("copy", "Copy (Ctrl+C)", self.copy_to_clipboard)
        make_btn("save", "Save (Ctrl+S)", self.save_to_file)
        make_btn("close", "Close (Esc)", self.close_overlay)
        self.bar.hide()

    def _refresh_color_btn(self):
        self.color_btn.setIcon(make_icon("color", self.color))

    def _style_text_edit(self):
        pt = 8 + self.pen_width * 2
        self.text_edit.setStyleSheet(
            f"background: rgba(255,255,255,210); color: {self.color.name()};"
            f"border: 1px dashed #888; font: {pt}pt 'Segoe UI';")
        self.text_edit.resize(260, int(pt * 2.4))

    def _select_tool(self, name, checked):
        for n, b in self.tool_buttons.items():
            if n != name:
                b.setChecked(False)
        self.tool = name if checked else None
        self.hot = None
        self.setCursor(Qt.ArrowCursor if self.tool == "move" else Qt.CrossCursor)
        self.update()

    def _pick_color(self):
        self.hide()  # avoid burying the native color dialog behind the topmost overlay
        c = QColorDialog.getColor(self.color, None, "Pick color")
        self.show()
        self.activateWindow()
        self.setFocus()
        self.bar.raise_()
        if c.isValid():
            self.color = c
            self._refresh_color_btn()
            if self.text_edit.isVisible():
                self._style_text_edit()

    def _undo(self):
        if self.annots:
            self.annots.pop()
            self.update()

    def _place_toolbar(self):
        self.bar.adjustSize()
        w, h = self.bar.width(), self.bar.height()
        x = max(0, min(self.sel.right() - w, self.width() - w))
        y = self.sel.bottom() + 8
        if y + h > self.height():
            y = self.sel.top() - h - 8
        if y < 0:
            y = self.sel.bottom() - h - 8
        self.bar.move(x, y)
        self.bar.show()
        self.bar.raise_()

    # ---------------- geometry helpers ----------------
    def _handles(self):
        r = self.sel
        cx, cy = r.center().x(), r.center().y()
        return {
            "tl": QPoint(r.left(), r.top()), "t": QPoint(cx, r.top()),
            "tr": QPoint(r.right(), r.top()), "r": QPoint(r.right(), cy),
            "br": QPoint(r.right(), r.bottom()), "b": QPoint(cx, r.bottom()),
            "bl": QPoint(r.left(), r.bottom()), "l": QPoint(r.left(), cy),
        }

    def _hit_handle(self, pos):
        for name, pt in self._handles().items():
            if abs(pos.x() - pt.x()) <= HANDLE + 2 and abs(pos.y() - pt.y()) <= HANDLE + 2:
                return name
        return None

    def _clamp(self, pos):
        return QPoint(max(0, min(pos.x(), self.width() - 1)),
                      max(0, min(pos.y(), self.height() - 1)))

    # ---------------- painting ----------------
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.drawPixmap(self.rect(), self.shot)
        p.fillRect(self.rect(), QColor(0, 0, 0, 120))

        if not self.sel.isNull():
            sx = self.shot.width() / self.width()
            sy = self.shot.height() / self.height()
            src = QRect(int(self.sel.x() * sx), int(self.sel.y() * sy),
                        int(self.sel.width() * sx), int(self.sel.height() * sy))
            p.drawPixmap(self.sel, self.shot, src)

            # annotations (clipped to selection)
            p.save()
            p.setClipRect(self.sel)
            for a in self.annots:
                draw_annotation(p, a)
            if self.cur:
                draw_annotation(p, self.cur)
            p.restore()

            # highlight for move tool
            if self.tool == "move" and self.state == "selected":
                idx = self.drag_i if self.mode == "drag" else self.hot
                if idx is not None and idx < len(self.annots):
                    p.save()
                    p.setClipRect(self.sel)
                    p.setPen(QPen(QColor("#b79bff"), 1, Qt.DashLine))
                    p.setBrush(Qt.NoBrush)
                    p.drawRect(self._annot_bounds(self.annots[idx]))
                    p.restore()

            # border (white dashed over subtle dark contrast so it stays crisp on both dark & light themes)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(0, 0, 0, 170), 1, Qt.SolidLine))
            p.drawRect(self.sel)
            p.setPen(QPen(QColor("#ffffff"), 1, Qt.DashLine))
            p.drawRect(self.sel)

            # handles
            if self.state == "selected":
                p.setPen(QPen(QColor(30, 30, 40, 220), 1))
                p.setBrush(QBrush(QColor("#ffffff")))
                for pt in self._handles().values():
                    p.drawRect(pt.x() - HANDLE // 2, pt.y() - HANDLE // 2, HANDLE, HANDLE)

            # brush-size preview under the cursor
            if (self.state == "selected" and self.tool and self.hover
                    and self.tool != "move" and self.sel.contains(self.hover)
                    and self.mode != "draw"):
                if self.tool == "text":
                    p.setFont(QFont("Segoe UI", 8 + self.pen_width * 2))
                    p.setPen(self.color)
                    p.drawText(self.hover + QPoint(8, -8), "Aa")
                else:
                    d = self.pen_width * 4 + 4 if self.tool == "marker" else self.pen_width
                    p.setPen(QPen(QColor(255, 255, 255, 220), 1))
                    p.setBrush(self.color)
                    p.drawEllipse(QPointF(self.hover), max(d, 2) / 2, max(d, 2) / 2)

            # size label
            label = f"{self.sel.width()} × {self.sel.height()}"
            p.setFont(QFont("Segoe UI", 9))
            ly = self.sel.top() - 22 if self.sel.top() > 24 else self.sel.top() + 4
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 180))
            p.drawRect(self.sel.left(), ly, 84, 18)
            p.setPen(QColor("white"))
            p.drawText(self.sel.left() + 6, ly + 13, label)

    # ---------------- mouse ----------------
    def mousePressEvent(self, e):
        pos = self._clamp(e.position().toPoint())

        if e.button() == Qt.RightButton:
            if self.state == "idle":
                self.close_overlay()
            elif self.state == "selected":
                if self.text_edit.isVisible():
                    self._commit_text()
                self._show_context_menu(e.globalPosition().toPoint())
            else:
                self._reset_selection()
            return
        if e.button() != Qt.LeftButton:
            return

        if self.text_edit.isVisible():
            self._commit_text()

        if self.state == "idle":
            self.state = "selecting"
            self.press_pos = pos
            self.sel = QRect(pos, pos)
            self.update()
            return

        if self.state == "selected":
            if self.tool == "move":
                i = self._hit_annot(pos)
                if i is not None:
                    self.mode, self.drag_i, self.last = "drag", i, pos
                    self.setCursor(Qt.ClosedHandCursor)
                    return
            elif self.tool and self.sel.contains(pos):
                self._begin_draw(pos)
                return
            h = self._hit_handle(pos)
            if h:
                self.mode, self.handle, self.sel0 = "resize", h, QRect(self.sel)
                self.press_pos = pos
            elif self.sel.contains(pos):
                self.mode, self.sel0 = "move", QRect(self.sel)
                self.press_pos = pos

    def mouseMoveEvent(self, e):
        pos = self._clamp(e.position().toPoint())
        self.hover = pos
        if self.tool == "move" and self.mode != "drag" and self.state == "selected":
            self.hot = self._hit_annot(pos)
        if self.tool:
            self.update()

        if self.state == "selecting":
            self.sel = QRect(self.press_pos, pos).normalized()
            self.update()
            return

        if self.state == "selected":
            if self.mode == "draw" and self.cur:
                self._update_draw(pos)
            elif self.mode == "drag" and self.drag_i is not None:
                self._move_annot(self.annots[self.drag_i], pos - self.last)
                self.last = pos
                self.update()
            elif self.mode == "move":
                d = pos - self.press_pos
                r = self.sel0.translated(d)
                dx = -r.left() if r.left() < 0 else (self.width() - 1 - r.right() if r.right() > self.width() - 1 else 0)
                dy = -r.top() if r.top() < 0 else (self.height() - 1 - r.bottom() if r.bottom() > self.height() - 1 else 0)
                self.sel = r.translated(dx, dy)
                self._place_toolbar()
                self.update()
            elif self.mode == "resize":
                r = QRect(self.sel0)
                if "l" in self.handle:
                    r.setLeft(pos.x())
                if "r" in self.handle:
                    r.setRight(pos.x())
                if "t" in self.handle:
                    r.setTop(pos.y())
                if "b" in self.handle:
                    r.setBottom(pos.y())
                self.sel = r.normalized()
                self._place_toolbar()
                self.update()
            else:
                # hover cursor
                if self.tool == "move" and self._hit_annot(pos) is not None:
                    self.setCursor(Qt.OpenHandCursor)
                elif self.tool and self.tool != "move" and self.sel.contains(pos):
                    self.setCursor(Qt.CrossCursor)
                elif self._hit_handle(pos) in ("tl", "br"):
                    self.setCursor(Qt.SizeFDiagCursor)
                elif self._hit_handle(pos) in ("tr", "bl"):
                    self.setCursor(Qt.SizeBDiagCursor)
                elif self._hit_handle(pos) in ("t", "b"):
                    self.setCursor(Qt.SizeVerCursor)
                elif self._hit_handle(pos) in ("l", "r"):
                    self.setCursor(Qt.SizeHorCursor)
                elif self.sel.contains(pos):
                    self.setCursor(Qt.SizeAllCursor)
                else:
                    self.setCursor(Qt.ArrowCursor)

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        if self.state == "selecting":
            if self.sel.width() < MIN_SEL or self.sel.height() < MIN_SEL:
                self._reset_selection()
            else:
                self.state = "selected"
                self._place_toolbar()
            self.update()
        elif self.mode == "draw" and self.cur:
            self._end_draw()
        if self.mode == "drag":
            self.drag_i = None
            self.setCursor(Qt.OpenHandCursor)
        self.mode = None
        self.handle = None

    def wheelEvent(self, e):
        if e.modifiers() & Qt.ControlModifier:
            step = 1 if e.angleDelta().y() > 0 else -1
            self.pen_width = max(1, min(24, self.pen_width + step))
            self.width_label.setText(f"{self.pen_width} px")
            if self.text_edit.isVisible():
                self._style_text_edit()
            self.update()
            e.accept()
        else:
            e.ignore()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close_overlay()
        elif e.key() == Qt.Key_Z and e.modifiers() & Qt.ControlModifier:
            self._undo()
        elif e.key() == Qt.Key_C and e.modifiers() & Qt.ControlModifier and self.state == "selected":
            self.copy_to_clipboard()
        elif e.key() == Qt.Key_S and e.modifiers() & Qt.ControlModifier and self.state == "selected":
            self.save_to_file()

    def _reset_selection(self):
        self.state = "idle"
        self.sel = QRect()
        self.annots.clear()
        self.cur = None
        self.bar.hide()
        self.text_edit.hide()
        self.setCursor(Qt.CrossCursor)
        self.update()

    # ---------------- moving drawings ----------------
    @staticmethod
    def _seg_dist(pt, a, b):
        ax, ay, bx, by = a.x(), a.y(), b.x(), b.y()
        dx, dy = bx - ax, by - ay
        if dx == 0 and dy == 0:
            return math.hypot(pt.x() - ax, pt.y() - ay)
        t = max(0, min(1, ((pt.x() - ax) * dx + (pt.y() - ay) * dy) / (dx * dx + dy * dy)))
        return math.hypot(pt.x() - (ax + t * dx), pt.y() - (ay + t * dy))

    def _annot_bounds(self, a):
        t = a["tool"]
        if t in ("pen", "marker"):
            xs = [q.x() for q in a["points"]]
            ys = [q.y() for q in a["points"]]
            r = QRect(QPoint(min(xs), min(ys)), QPoint(max(xs), max(ys)))
        elif t == "text":
            fm = QFontMetrics(QFont("Segoe UI", 8 + a["width"] * 2))
            r = QRect(a["p1"], fm.size(0, a["text"]))
        else:
            r = QRect(a["p1"], a["p2"]).normalized()
        return r.adjusted(-6, -6, 6, 6)

    def _hit_annot(self, pos):
        for i in range(len(self.annots) - 1, -1, -1):
            a = self.annots[i]
            t = a["tool"]
            tol = 8 + a["width"] // 2
            if t == "marker":
                tol = a["width"] * 2 + 4
            if t in ("pen", "marker"):
                pts = a["points"]
                if len(pts) == 1:
                    hit = math.hypot(pos.x() - pts[0].x(), pos.y() - pts[0].y()) <= tol
                else:
                    hit = any(self._seg_dist(pos, pts[k], pts[k + 1]) <= tol
                              for k in range(len(pts) - 1))
            elif t in ("line", "arrow"):
                hit = self._seg_dist(pos, a["p1"], a["p2"]) <= tol
            elif t == "rect":
                r = QRect(a["p1"], a["p2"]).normalized()
                c = (r.topLeft(), r.topRight(), r.bottomRight(), r.bottomLeft())
                hit = any(self._seg_dist(pos, c[k], c[(k + 1) % 4]) <= tol for k in range(4))
            else:  # text
                hit = self._annot_bounds(a).contains(pos)
            if hit:
                return i
        return None

    @staticmethod
    def _move_annot(a, d):
        for key in ("p1", "p2"):
            if key in a:
                a[key] = a[key] + d
        if "points" in a:
            a["points"] = [q + d for q in a["points"]]

    # ---------------- drawing tools ----------------
    def _begin_draw(self, pos):
        self.mode = "draw"
        t = self.tool
        base = {"tool": t, "color": QColor(self.color), "width": self.pen_width}
        if t in ("pen", "marker"):
            self.cur = {**base, "points": [pos]}
        elif t in ("line", "arrow", "rect"):
            self.cur = {**base, "p1": pos, "p2": pos}
        elif t == "text":
            self.mode = None
            self.text_pos = pos
            self._style_text_edit()
            self.text_edit.setText("")
            self.text_edit.move(pos)
            self.text_edit.show()
            self.text_edit.setFocus()
        self.update()

    def _update_draw(self, pos):
        if self.cur["tool"] in ("pen", "marker"):
            self.cur["points"].append(pos)
        else:
            self.cur["p2"] = pos
        self.update()

    def _end_draw(self):
        self.annots.append(self.cur)
        self.cur = None
        self.update()

    def _commit_text(self):
        txt = self.text_edit.text().strip()
        self.text_edit.hide()
        if txt:
            self.annots.append({"tool": "text", "color": QColor(self.color),
                                "width": self.pen_width, "p1": QPoint(self.text_pos), "text": txt})
        self.setFocus()
        self.update()

    # ---------------- output ----------------
    def render_result(self) -> QImage:
        sx = self.shot.width() / self.width()
        sy = self.shot.height() / self.height()
        out = QImage(int(self.sel.width() * sx), int(self.sel.height() * sy),
                     QImage.Format_ARGB32)
        out.fill(Qt.white)
        p = QPainter(out)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(sx, sy)
        p.translate(-self.sel.topLeft())
        p.drawPixmap(self.rect(), self.shot)
        for a in self.annots:
            draw_annotation(p, a)
        p.end()
        return out

    def copy_to_clipboard(self):
        if self.text_edit.isVisible():
            self._commit_text()
        QApplication.clipboard().setImage(self.render_result())
        self.close_overlay()

    def save_to_file(self):
        if self.text_edit.isVisible():
            self._commit_text()
        img = self.render_result()
        self.hide()  # so the dialog isn't buried under the topmost overlay
        folder = QStandardPaths.writableLocation(QStandardPaths.PicturesLocation)
        name = datetime.datetime.now().strftime("Screenshot_%Y%m%d_%H%M%S.png")
        path, _ = QFileDialog.getSaveFileName(
            None, "Save screenshot", f"{folder}/{name}",
            "PNG (*.png);;JPEG (*.jpg);;BMP (*.bmp)")
        if path:
            img.save(path)
            self.close_overlay()
        else:
            self.show()
            self.activateWindow()

    def upload_image(self):
        if not uploader.is_configured():
            self._show_upload_unavailable()
            return
        if self.text_edit.isVisible():
            self._commit_text()
        self.upload_requested.emit(self.render_result())
        self.close_overlay()

    def _show_context_menu(self, global_pos):
        menu = QMenu(self)
        menu.setWindowFlags(menu.windowFlags() | Qt.WindowStaysOnTopHint)
        menu.setStyleSheet(
            "QMenu { background: #1f1f27; color: #eeeef6; border: 1px solid #44445a;"
            " border-radius: 8px; padding: 6px 4px; font: 12px 'Segoe UI'; }"
            "QMenu::item { padding: 7px 18px 7px 12px; border-radius: 5px; }"
            "QMenu::item:selected { background: #6a3fd0; color: #ffffff; }"
            "QMenu::separator { height: 1px; background: #363649; margin: 4px 8px; }"
        )

        act_upload = menu.addAction(make_icon("upload"), "Upload")
        act_copy = menu.addAction(make_icon("copy"), "Copy (Ctrl+C)")
        act_save = menu.addAction(make_icon("save"), "Save... (Ctrl+S)")
        menu.addSeparator()
        act_reselect = menu.addAction(make_icon("move"), "Select new area")
        act_cancel = menu.addAction(make_icon("close"), "Cancel (Esc)")

        act_upload.triggered.connect(self.upload_image)
        act_copy.triggered.connect(self.copy_to_clipboard)
        act_save.triggered.connect(self.save_to_file)
        act_reselect.triggered.connect(self._reset_selection)
        act_cancel.triggered.connect(self.close_overlay)

        menu.exec(global_pos)

    def _show_upload_unavailable(self):
        self.hide()  # avoid burying modal dialog behind the topmost overlay
        box = QMessageBox(None)
        box.setWindowFlags(box.windowFlags() | Qt.WindowStaysOnTopHint)
        box.setWindowTitle("Upload")
        box.setIcon(QMessageBox.NoIcon)
        box.setText("Upload is coming soon")
        box.setInformativeText(
            "Cloud upload and share links aren't set up yet.\n"
            "You can still Copy or Save your screenshot.")
        box.setStandardButtons(QMessageBox.Ok)
        box.setStyleSheet(
            "QMessageBox { background: #1f1f27; }"
            "QLabel { color: #eeeef6; font: 13px 'Segoe UI'; min-width: 280px; }"
            "QPushButton { background: #6a3fd0; color: white; border: none;"
            " border-radius: 8px; padding: 7px 22px; min-width: 70px; }"
            "QPushButton:hover { background: #7d52e3; }")
        box.exec()
        self.show()
        self.activateWindow()
        self.setFocus()

    def close_overlay(self):
        self.close()

    def closeEvent(self, e):
        self.finished.emit()
        super().closeEvent(e)


# --------------------------------------------------------------------------
# App: tray icon + global hotkey
# --------------------------------------------------------------------------
class HotkeyBridge(QObject):
    triggered = Signal()


UPLOAD_POPUP_QSS = """
QFrame#popup {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #2c2c36, stop:1 #1b1b22);
    border: 1px solid #44445a;
    border-radius: 12px;
}
QLabel#title {
    color: #eeeef6;
    font: 600 13px 'Segoe UI';
}
QLabel#sub {
    color: #b9b9cf;
    font: 12px 'Segoe UI';
}
QLabel#link {
    color: #c6a8ff;
    font: 12px 'Segoe UI';
}
QProgressBar {
    background: #14141b;
    border: 1px solid #353548;
    border-radius: 5px;
    height: 8px;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #8a5fd5, stop:1 #a57df0);
    border-radius: 4px;
}
QPushButton#primary {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #8a5fd5, stop:1 #6a3fd0);
    color: #ffffff;
    border: none;
    border-radius: 7px;
    padding: 6px 14px;
    font: 600 12px 'Segoe UI';
}
QPushButton#primary:hover { background: #9b73e4; }
QPushButton#secondary {
    background: rgba(255, 255, 255, 18);
    color: #eeeef6;
    border: 1px solid #44445a;
    border-radius: 7px;
    padding: 6px 12px;
    font: 600 12px 'Segoe UI';
}
QPushButton#secondary:hover { background: rgba(255, 255, 255, 32); }
QPushButton#closeBtn {
    background: transparent;
    color: #9b9bb5;
    border: none;
    border-radius: 6px;
    font: 600 14px 'Segoe UI';
    padding: 0 4px;
}
QPushButton#closeBtn:hover {
    background: rgba(255, 255, 255, 24);
    color: #ffffff;
}
"""


class UploadPopup(QWidget):
    cancel_requested = Signal()

    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedWidth(340)
        self._url = ""
        self._auto_close_ms = 0

        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 12)

        self.card = QFrame()
        self.card.setObjectName("popup")
        self.card.setStyleSheet(UPLOAD_POPUP_QSS)
        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(24)
        shadow.setOffset(0, 6)
        shadow.setColor(QColor(0, 0, 0, 180))
        self.card.setGraphicsEffect(shadow)
        outer.addWidget(self.card)

        root = QVBoxLayout(self.card)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(9)

        header = QHBoxLayout()
        header.setSpacing(8)
        self.badge = QLabel()
        self.badge.setFixedSize(10, 10)
        header.addWidget(self.badge)

        self.title_lbl = QLabel("Uploading...")
        self.title_lbl.setObjectName("title")
        header.addWidget(self.title_lbl, 1)

        self.close_btn = QPushButton("×")
        self.close_btn.setObjectName("closeBtn")
        self.close_btn.setFixedSize(24, 24)
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.clicked.connect(self._on_close)
        header.addWidget(self.close_btn)
        root.addLayout(header)

        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        root.addWidget(self.progress)

        self.msg_lbl = QLabel()
        self.msg_lbl.setObjectName("sub")
        self.msg_lbl.setWordWrap(True)
        root.addWidget(self.msg_lbl)

        self.link_lbl = QLabel()
        self.link_lbl.setObjectName("link")
        self.link_lbl.setCursor(Qt.PointingHandCursor)
        self.link_lbl.setTextInteractionFlags(Qt.TextBrowserInteraction)
        self.link_lbl.linkActivated.connect(lambda u: QDesktopServices.openUrl(QUrl(u)))
        root.addWidget(self.link_lbl)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch(1)

        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setObjectName("secondary")
        self.cancel_btn.setCursor(Qt.PointingHandCursor)
        self.cancel_btn.clicked.connect(self._on_cancel)
        btn_row.addWidget(self.cancel_btn)

        self.open_btn = QPushButton("Open")
        self.open_btn.setObjectName("secondary")
        self.open_btn.setCursor(Qt.PointingHandCursor)
        self.open_btn.clicked.connect(self._on_open)
        btn_row.addWidget(self.open_btn)

        self.copy_btn = QPushButton("Copy")
        self.copy_btn.setObjectName("primary")
        self.copy_btn.setCursor(Qt.PointingHandCursor)
        self.copy_btn.clicked.connect(self._on_copy)
        btn_row.addWidget(self.copy_btn)
        root.addLayout(btn_row)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)

    def _set_badge(self, color: str):
        self.badge.setStyleSheet(f"background: {color}; border-radius: 5px;")

    def _place_bottom_right(self):
        self.adjustSize()
        geo = QApplication.primaryScreen().availableGeometry()
        x = geo.right() - self.width() - 12
        y = geo.bottom() - self.height() - 12
        self.move(x, y)

    def show_uploading(self):
        self._timer.stop()
        self._auto_close_ms = 0
        self._url = ""
        self._set_badge("#8a5fd5")
        self.title_lbl.setText("Uploading image...")
        self.progress.setRange(0, 0)
        self.progress.show()
        self.msg_lbl.hide()
        self.link_lbl.hide()
        self.cancel_btn.show()
        self.open_btn.hide()
        self.copy_btn.hide()
        self._place_bottom_right()
        self.show()
        self.raise_()

    def set_progress(self, pct: int):
        if pct > 0 and self.progress.maximum() == 0:
            self.progress.setRange(0, 100)
        if self.progress.maximum() == 100:
            self.progress.setValue(pct)
            if pct >= 90:
                self.title_lbl.setText("Finishing upload...")

    def show_success(self, url: str):
        self._url = url
        self._set_badge("#38b87c")
        self.title_lbl.setText("Uploaded & link copied")
        self.progress.hide()
        self.msg_lbl.hide()

        metrics = QFontMetrics(self.link_lbl.font())
        elided = metrics.elidedText(url, Qt.ElideMiddle, 285)
        self.link_lbl.setText(f'<a href="{url}" style="color:#c6a8ff; text-decoration:none;">{elided}</a>')
        self.link_lbl.setToolTip(url)
        self.link_lbl.show()

        self.cancel_btn.hide()
        self.open_btn.show()
        self.copy_btn.setText("Copy")
        self.copy_btn.show()
        self._place_bottom_right()
        self.show()
        self.raise_()

        self._auto_close_ms = 12000
        self._timer.start(self._auto_close_ms)

    def show_error(self, message: str):
        self._url = ""
        self._set_badge("#e05260")
        self.title_lbl.setText("Upload failed")
        self.progress.hide()
        self.link_lbl.hide()
        self.msg_lbl.setText(message)
        self.msg_lbl.show()
        self.cancel_btn.setText("Close")
        self.cancel_btn.show()
        self.open_btn.hide()
        self.copy_btn.hide()
        self._place_bottom_right()
        self.show()
        self.raise_()

        self._auto_close_ms = 10000
        self._timer.start(self._auto_close_ms)

    def _on_cancel(self):
        self._timer.stop()
        if self.progress.isVisible():
            self.cancel_requested.emit()
        self.hide()

    def _on_close(self):
        self._on_cancel()

    def _on_copy(self):
        if not self._url:
            return
        QApplication.clipboard().setText(self._url)
        self.copy_btn.setText("Copied!")
        QTimer.singleShot(1500, lambda: self.copy_btn.setText("Copy") if self.isVisible() else None)

    def _on_open(self):
        if self._url:
            QDesktopServices.openUrl(QUrl(self._url))

    def enterEvent(self, e):
        self._timer.stop()
        super().enterEvent(e)

    def leaveEvent(self, e):
        if self._auto_close_ms > 0:
            self._timer.start(self._auto_close_ms)
        super().leaveEvent(e)


class UploadBridge(QObject):
    progress = Signal(int, int)
    done = Signal(int, str)
    failed = Signal(int, str)


class App:
    def __init__(self):
        self.app = QApplication(sys.argv)
        self._lock = QLockFile(QDir.temp().filePath("SnapShot.lock"))
        self._lock.setStaleLockTime(0)
        if not self._lock.tryLock(0):
            sys.exit(0)

        self.app.setQuitOnLastWindowClosed(False)
        self.overlay = None
        self._upload_seq = 0
        self._cancel_event = None
        self.upload_popup = UploadPopup()
        self.upload_popup.cancel_requested.connect(self.cancel_upload)

        pm = QPixmap(64, 64)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(QColor("#8a5fd5"))
        p.setPen(Qt.NoPen)
        p.drawEllipse(4, 4, 56, 56)
        p.setBrush(QColor("white"))
        p.drawRect(20, 22, 24, 20)
        p.end()
        self.tray = QSystemTrayIcon(QIcon(pm))
        self.tray.setToolTip("SnapShot - press PrtScn to capture")

        menu = QMenu()
        act_cap = QAction("Capture (PrtScn)", menu)
        act_cap.triggered.connect(lambda: QTimer.singleShot(250, self.capture))
        act_quit = QAction("Quit", menu)
        act_quit.triggered.connect(self.quit)
        menu.addAction(act_cap)
        menu.addSeparator()
        menu.addAction(act_quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda r: QTimer.singleShot(250, self.capture) if r == QSystemTrayIcon.Trigger else None)
        self.tray.show()

        self.bridge = HotkeyBridge()
        self.bridge.triggered.connect(self.capture)
        self.up_bridge = UploadBridge()
        self.up_bridge.progress.connect(self._upload_progress)
        self.up_bridge.done.connect(self._upload_done)
        self.up_bridge.failed.connect(self._upload_failed)
        self.listener = keyboard.Listener(on_press=self._on_key)
        self.listener.start()

        # If this app was uninstalled while still running (Windows can delete
        # a running exe's file), quit so the Print Screen hook is released
        # and the app never reacts to keys after an uninstall.
        self.uninstall_timer = QTimer(self.app)
        self.uninstall_timer.timeout.connect(self._check_uninstalled)
        self.uninstall_timer.start(30000)

    def _check_uninstalled(self):
        if getattr(sys, 'frozen', False) and not os.path.exists(sys.executable):
            self.quit()

    def _on_key(self, key):
        if key == keyboard.Key.print_screen:
            self.bridge.triggered.emit()

    def capture(self):
        if self.overlay is not None:
            return
        screen = QApplication.primaryScreen()
        geo = screen.virtualGeometry()
        pix = screen.grabWindow(0, geo.x(), geo.y(), geo.width(), geo.height())
        self.overlay = Overlay(pix, geo)
        self.overlay.finished.connect(self._overlay_done)
        self.overlay.upload_requested.connect(self.start_upload)
        self.overlay.show()
        self.overlay.activateWindow()
        self.overlay.setFocus()

    def start_upload(self, img):
        if self._cancel_event is not None:
            self._cancel_event.set()
        self._upload_seq += 1
        seq = self._upload_seq
        cancel_event = threading.Event()
        self._cancel_event = cancel_event

        buf = QBuffer()
        buf.open(QIODevice.WriteOnly)
        img.save(buf, "PNG")
        data = bytes(buf.data())

        self.upload_popup.cancel_btn.setText("Cancel")
        self.upload_popup.show_uploading()

        def worker():
            try:
                link = uploader.upload_png(
                    data,
                    cancel_event=cancel_event,
                    progress_cb=lambda pct: self.up_bridge.progress.emit(seq, pct),
                )
                if not cancel_event.is_set():
                    self.up_bridge.done.emit(seq, link)
            except uploader.UploadCancelled:
                pass
            except uploader.UploadError as e:
                if not cancel_event.is_set():
                    self.up_bridge.failed.emit(seq, str(e))
            except Exception:
                if not cancel_event.is_set():
                    self.up_bridge.failed.emit(seq, "Upload failed. Please try again.")

        threading.Thread(target=worker, daemon=True).start()

    def cancel_upload(self):
        if self._cancel_event is not None:
            self._cancel_event.set()

    def _upload_progress(self, seq, pct):
        if seq == self._upload_seq and not (self._cancel_event and self._cancel_event.is_set()):
            self.upload_popup.set_progress(pct)

    def _upload_done(self, seq, link):
        if seq != self._upload_seq or (self._cancel_event and self._cancel_event.is_set()):
            return
        QApplication.clipboard().setText(link)
        self.upload_popup.show_success(link)

    def _upload_failed(self, seq, msg):
        if seq != self._upload_seq or (self._cancel_event and self._cancel_event.is_set()):
            return
        self.upload_popup.show_error(msg)

    def _overlay_done(self):
        self.overlay = None

    def quit(self):
        self.cancel_upload()
        self.upload_popup.close()
        self.listener.stop()
        self.tray.hide()
        self._lock.unlock()
        self.app.quit()

    def run(self):
        sys.exit(self.app.exec())


if __name__ == "__main__":
    App().run()

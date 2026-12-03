"""Generate multi-size app.ico and a 256px preview PNG for SnapShot."""
from pathlib import Path
import struct
import sys

from PySide6.QtCore import QBuffer, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPen

SIZES = [16, 24, 32, 48, 64, 128, 256]
BG_COLOR = QColor("#8a5fd5")
FG_COLOR = QColor("#ffffff")


def render_icon(size: int) -> QImage:
    """Render the SnapShot icon at the given square pixel size."""
    img = QImage(size, size, QImage.Format_RGBA8888)
    img.fill(Qt.transparent)

    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)

    # Rounded purple square background
    pad = size * 0.0625
    bg_rect = QRectF(pad, pad, size - 2 * pad, size - 2 * pad)
    radius = size * 0.21
    p.setPen(Qt.NoPen)
    p.setBrush(BG_COLOR)
    p.drawRoundedRect(bg_rect, radius, radius)

    # Subtle inner captured-region tint
    inset = size * 0.27
    frame = QRectF(inset, inset, size - 2 * inset, size - 2 * inset)
    p.setBrush(QColor(255, 255, 255, 38))
    p.drawRect(frame)

    # Four white corner brackets (capture-frame / crop glyph)
    stroke = max(1.6, size * 0.082)
    arm = size * 0.145
    pen = QPen(FG_COLOR, stroke, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)

    l, t, r, b = frame.left(), frame.top(), frame.right(), frame.bottom()
    # Top-left
    p.drawPolyline([QPointF(l, t + arm), QPointF(l, t), QPointF(l + arm, t)])
    # Top-right
    p.drawPolyline([QPointF(r - arm, t), QPointF(r, t), QPointF(r, t + arm)])
    # Bottom-right
    p.drawPolyline([QPointF(r, b - arm), QPointF(r, b), QPointF(r - arm, b)])
    # Bottom-left
    p.drawPolyline([QPointF(l + arm, b), QPointF(l, b), QPointF(l, b - arm)])

    # Small center crosshair / reticle for sizes >= 24px
    if size >= 24:
        cx = size * 0.5
        cy = size * 0.5
        cross = size * 0.065
        cross_pen = QPen(FG_COLOR, max(1.4, stroke * 0.72), Qt.SolidLine, Qt.RoundCap)
        p.setPen(cross_pen)
        p.drawLine(QPointF(cx - cross, cy), QPointF(cx + cross, cy))
        p.drawLine(QPointF(cx, cy - cross), QPointF(cx, cy + cross))

    p.end()
    return img


def image_to_png_bytes(img: QImage) -> bytes:
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    if not img.save(buf, "PNG"):
        raise RuntimeError("Failed to encode icon frame as PNG")
    return bytes(buf.data())


def write_ico(path: Path, frames: list[tuple[int, bytes]]) -> None:
    """Write a Windows ICO file containing PNG-encoded frames."""
    count = len(frames)
    header = struct.pack("<HHH", 0, 1, count)
    offset = 6 + 16 * count
    entries = []
    blobs = []

    for size, png_bytes in frames:
        dim = 0 if size >= 256 else size
        entries.append(
            struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(png_bytes), offset)
        )
        blobs.append(png_bytes)
        offset += len(png_bytes)

    path.write_bytes(header + b"".join(entries) + b"".join(blobs))


def main() -> None:
    _app = QGuiApplication.instance() or QGuiApplication(sys.argv)
    root = Path(__file__).resolve().parent.parent
    assets_dir = root / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    frames: list[tuple[int, bytes]] = []
    preview_img: QImage | None = None

    for size in SIZES:
        img = render_icon(size)
        frames.append((size, image_to_png_bytes(img)))
        if size == 256:
            preview_img = img

    ico_path = assets_dir / "app.ico"
    write_ico(ico_path, frames)

    if preview_img is not None:
        preview_path = assets_dir / "app_preview.png"
        if not preview_img.save(str(preview_path), "PNG"):
            raise RuntimeError(f"Failed to save preview PNG to {preview_path}")

    print(f"Generated {ico_path} with sizes {SIZES}")
    print(f"Generated {assets_dir / 'app_preview.png'} (256x256)")


if __name__ == "__main__":
    main()

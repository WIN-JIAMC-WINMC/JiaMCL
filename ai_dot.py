"""启动器内的 AI 悬浮按钮：头像图标 + 可拖动 + 单击打开 AI 页。"""
import os

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QCursor, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QWidget


def asset_path(name: str) -> str:
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "assets", name)


class AIDot(QWidget):
    """64×64 圆角方形悬浮按钮，头像为抠好的角色图。"""

    SIZE = 62

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.setFixedSize(self.SIZE, self.SIZE)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("AI 助手：点一下打开")
        self._press = None
        self._moved = False
        self._pm = QPixmap(asset_path("ai_avatar.png"))
        if self._pm.isNull():
            self._pm = QPixmap(self.SIZE, self.SIZE)
            self._pm.fill(QColor("#FFFFFF"))

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = self.rect()
        path = QPainterPath()
        path.addRoundedRect(r.x(), r.y(), r.width(), r.height(), 14, 14)
        p.setClipPath(path)
        img = self._pm.scaled(r.width(), r.height(), Qt.KeepAspectRatioByExpanding,
                              Qt.SmoothTransformation)
        x = r.x() + (r.width() - img.width()) // 2
        y = r.y() + (r.height() - img.height()) // 2
        p.drawPixmap(x, y, img)

    # 拖动 / 点击
    def mousePressEvent(self, event):  # noqa: N802
        if event.button() == Qt.LeftButton:
            self._press = event.globalPosition().toPoint()
            self._moved = False
            self.raise_()
            event.accept()

    def mouseMoveEvent(self, event):  # noqa: N802
        if self._press is None or not (event.buttons() & Qt.LeftButton):
            return
        delta = event.globalPosition().toPoint() - self._press
        if not self._moved and delta.manhattanLength() < 5:
            return
        self._moved = True
        new_pos = self.pos() + delta
        self.move(self._clamp(new_pos))
        self._press = event.globalPosition().toPoint()
        event.accept()

    def mouseReleaseEvent(self, event):  # noqa: N802
        if event.button() == Qt.LeftButton:
            press, self._press = self._press, None
            if not self._moved:
                self.win.open_ai()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _clamp(self, pos: QPoint) -> QPoint:
        parent = self.parentWidget()
        if parent is None:
            return pos
        max_x = max(0, parent.width() - self.width())
        max_y = max(0, parent.height() - self.height())
        return QPoint(max(0, min(pos.x(), max_x)), max(0, min(pos.y(), max_y)))

    def place_default(self):
        parent = self.parentWidget()
        if parent is None:
            return
        m = 18
        self.move(self._clamp(QPoint(parent.width() - self.width() - m,
                                     parent.height() - self.height() - 190)))

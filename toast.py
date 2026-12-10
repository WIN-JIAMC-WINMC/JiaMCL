"""右下角浮层提示：显示若干秒后自动消失。"""
from PySide6.QtCore import QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsOpacityEffect, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from .theme import INK, MUTED, PRIMARY, PRIMARY_SOFT


class Toast(QWidget):
    def __init__(self, parent, title, text="", seconds=4, accent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        self._accent = QColor(accent or PRIMARY)
        self.setFixedWidth(286)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(10)
        dot = QLabel("✔")
        dot.setFixedSize(22, 22)
        dot.setAlignment(Qt.AlignCenter)
        dot.setStyleSheet(
            f"background:{self._accent.name()}22; color:{self._accent.name()};"
            "border-radius:11px; font-size:12px; font-weight:700;")
        lay.addWidget(dot, 0, Qt.AlignTop)
        box = QVBoxLayout()
        box.setSpacing(2)
        self.title_lb = QLabel(title)
        self.title_lb.setStyleSheet(f"font-size:12.5px; font-weight:700; color:{INK};")
        box.addWidget(self.title_lb)
        if text:
            self.text_lb = QLabel(text)
            self.text_lb.setWordWrap(True)
            self.text_lb.setStyleSheet(f"font-size:11px; color:{MUTED};")
            box.addWidget(self.text_lb)
        lay.addLayout(box, 1)

        self._effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._effect)
        self._anim = QPropertyAnimation(self._effect, b"opacity", self)
        self._anim.setDuration(220)

        self.adjustSize()
        self.setFixedWidth(286)
        self.adjustSize()
        self._effect.setOpacity(0.0)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.start()
        QTimer.singleShot(max(1200, int(seconds * 1000)), self._fade_out)

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.rect().adjusted(1, 1, -1, -1)
        path = QPainterPath()
        path.addRoundedRect(r.x(), r.y(), r.width(), r.height(), 12, 12)
        p.fillPath(path, QColor("#FFFFFF"))
        p.setPen(QPen(QColor("#E9EDF3"), 1))
        p.drawPath(path)
        # 左侧色条
        bar = QPainterPath()
        bar.addRoundedRect(r.x(), r.y(), 4, r.height(), 2, 2)
        p.fillPath(bar, self._accent)
        p.end()

    def update_text(self, text=""):
        try:
            if text and hasattr(self, "text_lb"):
                self.text_lb.setText(text)
            self.adjustSize()
            self.setFixedWidth(286)
            self.adjustSize()
        except Exception:
            pass

    def _fade_out(self):
        self._anim.stop()
        self._anim.setStartValue(self._effect.opacity())
        self._anim.setEndValue(0.0)
        self._anim.finished.connect(self._bye)
        self._anim.start()

    def _bye(self):
        host = self.parent()
        try:
            if host is not None and hasattr(host, "_drop_toast"):
                host._drop_toast(self)
        except Exception:
            pass
        self.hide()
        self.deleteLater()
"""音乐总页：QQ 音乐 / 网易云音乐 两个子页，同一时间只显示一个。"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QButtonGroup, QHBoxLayout, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from . import theme as _theme

TABS = [("QQ 音乐", 0), ("网易云音乐", 1)]


class MusicHub(QWidget):
    def __init__(self, win, qq_page, netease_page):
        super().__init__(win)
        self.win = win
        self.qq_page = qq_page
        self.netease_page = netease_page

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons = []
        for text, idx in TABS:
            b = QPushButton(text)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedHeight(32)
            b.setStyleSheet(
                "QPushButton{background:#FFFFFF; border:1px solid #E6EAF2;"
                "border-radius:16px; padding:0 16px; font-size:13px; color:#5B6675;}"
                "QPushButton:hover{background:#F7F9FC;}"
                "QPushButton:checked{background:%s; border:1px solid %s; color:#FFFFFF;"
                "font-weight:700;}" % (_theme.PRIMARY, _theme.PRIMARY))
            b.clicked.connect(lambda _=False, i=idx: self.show_tab(i))
            self.group.addButton(b, idx)
            self.buttons.append(b)
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)

        self.stack = QStackedWidget()
        self.stack.addWidget(qq_page)
        self.stack.addWidget(netease_page)
        lay.addWidget(self.stack, 1)

        self.buttons[0].setChecked(True)

    def show_tab(self, idx: int):
        idx = 1 if idx == 1 else 0
        self.stack.setCurrentIndex(idx)
        self.buttons[idx].setChecked(True)
        page = self.stack.currentWidget()
        try:
            page.refresh()
        except Exception:
            pass

    def refresh(self):
        page = self.stack.currentWidget()
        try:
            page.refresh()
        except Exception:
            pass

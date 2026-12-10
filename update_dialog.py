"""发现新版本时的提示框。"""
import webbrowser

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QPushButton,
                               QVBoxLayout)

from .theme import PRIMARY_DARK, label, make_icon


class UpdateDialog(QDialog):
    def __init__(self, parent, info: dict):
        super().__init__(parent)
        self.info = info or {}
        self.setWindowTitle("发现新版本")
        self.setModal(True)
        self.setFixedWidth(400)
        self.setStyleSheet("QDialog{background:#FFFFFF; border-radius:12px;}")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 18)
        lay.setSpacing(10)

        lay.addWidget(label(f"发现新版本 v{self.info.get('version','')}", "H2"))
        lay.addWidget(label(
            f"当前 v{self.info.get('current','')}，建议更新到 v{self.info.get('version','')}。"
            "更新会保留账号、配置和游戏目录。", "MutedSm", wrap=True))

        notes = (self.info.get("notes") or "").strip()
        if notes:
            n = QLabel(notes)
            n.setWordWrap(True)
            n.setStyleSheet(
                "background:#F7F9FC; border:1px solid #EFF2F7; border-radius:10px;"
                "padding:10px 12px; color:#4B5563; font-size:12px;")
            lay.addWidget(n)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addStretch(1)
        if self.info.get("url"):
            go = QPushButton("  去下载")
            go.setObjectName("Primary")
            go.setIcon(make_icon("download", "#FFFFFF", 15))
            go.setCursor(Qt.PointingHandCursor)
            go.setMinimumHeight(34)
            go.clicked.connect(self.open_download)
            row.addWidget(go)
        later = QPushButton("稍后")
        later.setObjectName("Ghost")
        later.setCursor(Qt.PointingHandCursor)
        later.clicked.connect(self.reject)
        row.addWidget(later)
        lay.addLayout(row)

    def open_download(self):
        try:
            webbrowser.open(self.info.get("url") or "")
        except Exception:
            pass
        self.accept()

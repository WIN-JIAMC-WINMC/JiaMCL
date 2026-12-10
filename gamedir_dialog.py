"""「添加已有文件夹」对话框（PCL 风格）。"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QFileDialog, QHBoxLayout, QLabel,
                               QPushButton, QVBoxLayout, QWidget)

from core import gamedir
from core.config import cfg

from .theme import Badge, Card, HLine, icon_button, label, make_icon


class GameDirDialog(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.chosen = ""
        self.setWindowTitle("添加已有文件夹")
        self.setFixedWidth(560)
        self.setStyleSheet(win.styleSheet())
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(12)

        lay.addWidget(label("添加已有文件夹", "H1"))
        tip = label("选一个已有的 .minecraft 目录（或整合包根目录），启动器会识别里面的版本，"
                    "模组、存档、资源包都跟着这个目录走。", "Muted")
        tip.setWordWrap(True)
        lay.addWidget(tip)

        self.list_layout = QVBoxLayout()
        self.list_layout.setSpacing(8)
        lay.addLayout(self.list_layout)

        row = QHBoxLayout()
        browse = QPushButton("  浏览文件夹…")
        browse.setObjectName("Primary")
        browse.setIcon(make_icon("folder", "#FFFFFF", 15))
        browse.setCursor(Qt.PointingHandCursor)
        browse.clicked.connect(self.browse)
        row.addWidget(browse)
        row.addStretch(1)
        cancel = QPushButton("取消")
        cancel.setObjectName("Ghost")
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)
        lay.addLayout(row)

        self._fill()

    def _clear(self):
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

    def _fill(self):
        self._clear()
        items = gamedir.recent_dirs()
        current = str(cfg.game_dir)
        if not items:
            empty = Card(soft=True)
            ev = QVBoxLayout(empty)
            ev.setContentsMargins(16, 14, 16, 14)
            ev.addWidget(label("还没有添加过文件夹", "MutedSm"))
            self.list_layout.addWidget(empty)
            return
        for it in items:
            info = gamedir.detect(it["path"])
            card = Card()
            h = QHBoxLayout(card)
            h.setContentsMargins(14, 10, 14, 10)
            h.setSpacing(10)
            box = QVBoxLayout()
            box.setSpacing(1)
            box.addWidget(label(it["name"], "H3"))
            path_label = label(it["path"], "MutedSm")
            path_label.setWordWrap(True)
            box.addWidget(path_label)
            h.addLayout(box, 1)
            if it["path"] == current:
                h.addWidget(Badge("当前使用", "pink"))
            else:
                h.addWidget(Badge(f"{len(info['versions'])} 个版本", "gray"))
                use = QPushButton("使用")
                use.setObjectName("Ghost")
                use.setCursor(Qt.PointingHandCursor)
                use.clicked.connect(lambda _=False, p=it["path"]: self.use(p))
                h.addWidget(use)
            self.list_layout.addWidget(card)

    def browse(self):
        path = QFileDialog.getExistingDirectory(self, "选择 Minecraft 文件夹",
                                                str(cfg.game_dir))
        if not path:
            return
        info = gamedir.detect(path)
        if not info["ok"]:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(self, "这个文件夹不能用", info["reason"])
            return
        self.chosen = info["path"]
        gamedir.remember(info["path"])
        self.accept()

    def use(self, path):
        self.chosen = path
        self.accept()


def pick_game_dir(win) -> str:
    dlg = GameDirDialog(win)
    if dlg.exec() == QDialog.Accepted and dlg.chosen:
        return gamedir.switch_to(dlg.chosen)
    return ""
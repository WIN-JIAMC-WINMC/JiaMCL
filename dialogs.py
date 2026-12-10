"""账号切换与崩溃分析弹窗。"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QInputDialog, QLabel,
                               QPushButton, QScrollArea, QVBoxLayout, QWidget)

from core import accounts, auth, crash
from core.config import cfg
from core.launch import offline_uuid

from .theme import CARD, Badge, Card, HLine, icon_button, label, make_icon


class AccountDialog(QDialog):
    """多账号管理：列出、切换、删除、添加微软 / 离线账号。"""

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.setWindowTitle("账号管理")
        self.setFixedSize(520, 480)
        self.setStyleSheet(f"QDialog{{background:{CARD};}}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(12)
        lay.addWidget(label("账号", "H1"))
        lay.addWidget(label("切换账号不影响已装的实例，正版账号才能进正版服务器", "Muted"))

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        inner = QWidget()
        self.list_box = QVBoxLayout(inner)
        self.list_box.setContentsMargins(0, 0, 4, 0)
        self.list_box.setSpacing(8)
        scroll.setWidget(inner)
        lay.addWidget(scroll, 1)

        row = QHBoxLayout()
        row.setSpacing(8)
        ms = QPushButton("  添加微软账号")
        ms.setObjectName("Primary")
        ms.setIcon(make_icon("user", "#FFFFFF", 15))
        ms.setCursor(Qt.PointingHandCursor)
        ms.clicked.connect(self.add_microsoft)
        row.addWidget(ms)
        off = QPushButton("  添加离线账号")
        off.setObjectName("Ghost")
        off.setCursor(Qt.PointingHandCursor)
        off.clicked.connect(self.add_offline)
        row.addWidget(off)
        ext = QPushButton("  外置登录")
        ext.setObjectName("Ghost")
        ext.setCursor(Qt.PointingHandCursor)
        ext.clicked.connect(self.add_authlib)
        row.addWidget(ext)
        row.addStretch(1)
        close = QPushButton("关闭")
        close.setObjectName("Ghost")
        close.clicked.connect(self.accept)
        row.addWidget(close)
        lay.addLayout(row)

        self._fill()

    def _fill(self):
        try:
            accounts.sync_from_config()
        except Exception:
            pass
        while self.list_box.count():
            item = self.list_box.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

        items = accounts.list_accounts() or []
        cur = accounts.current() or {}
        if not items:
            card = Card(soft=True)
            cv = QVBoxLayout(card)
            cv.setContentsMargins(16, 16, 16, 16)
            cv.addWidget(label("还没有保存的账号", "MutedSm"))
            self.list_box.addWidget(card)
            self.list_box.addStretch(1)
            return

        for acc in items:
            card = Card()
            h = QHBoxLayout(card)
            h.setContentsMargins(14, 12, 14, 12)
            h.setSpacing(10)
            box = QVBoxLayout()
            box.setSpacing(2)
            name_row = QHBoxLayout()
            name_row.setSpacing(6)
            name_row.addWidget(label(acc.get("name") or "未命名", "H3"))
            if acc.get("uuid") and acc.get("uuid") == cur.get("uuid"):
                name_row.addWidget(Badge("当前", "pink"))
            if accounts.is_expired(acc):
                name_row.addWidget(Badge("令牌过期", "gray"))
            name_row.addStretch(1)
            box.addLayout(name_row)
            acc_type = (acc.get("type") or "").lower()
            if acc_type == "authlib":
                kind = f"{acc.get('server') or '外置登录'} · 外置登录"
            elif acc.get("access_token"):
                kind = "微软正版"
            else:
                kind = "离线"
            box.addWidget(label(kind, "MutedSm"))
            h.addLayout(box, 1)

            use = QPushButton("切换")
            use.setObjectName("Ghost")
            use.setEnabled(acc.get("uuid") != cur.get("uuid"))
            use.setCursor(Qt.PointingHandCursor)
            use.clicked.connect(lambda _=False, a=acc: self.switch_to(a))
            h.addWidget(use)

            rm = icon_button("close", "#8B95A3", 13, "", "Soft", "删除账号")
            rm.clicked.connect(lambda _=False, a=acc: self.remove(a))
            h.addWidget(rm)
            self.list_box.addWidget(card)
        self.list_box.addStretch(1)

    def switch_to(self, acc):
        accounts.activate_account(acc.get("uuid") or "")
        try:
            self.win.home.refresh_account()
        except Exception:
            pass
        try:
            self.win.sidebar.refresh_user()
        except Exception:
            pass
        self._fill()

    def remove(self, acc):
        accounts.remove(acc.get("uuid") or "")
        self._fill()
        try:
            self.win.home.refresh_account()
        except Exception:
            pass

    def add_microsoft(self):
        from .msa_dialog import MSALoginDialog
        dlg = MSALoginDialog(self.win)
        if dlg.exec() == QDialog.Accepted:
            try:
                from core import accounts as acc_api
                acc = cfg.get("account") or {}
                if acc:
                    acc_api.add(acc, activate=True)
            except Exception:
                pass
            try:
                self.win.home.refresh_account()
                self.win.sidebar.refresh_user()
            except Exception:
                pass
        self._fill()

    def add_authlib(self):
        from .authlib_dialog import AuthlibLoginDialog
        dlg = AuthlibLoginDialog(self.win)
        if dlg.exec() == QDialog.Accepted and dlg.account:
            try:
                self.win.home.refresh_account()
                self.win.sidebar.refresh_user()
            except Exception:
                pass
        self._fill()

    def add_offline(self):
        name, ok = QInputDialog.getText(self, "离线账号", "玩家名（3-16 位英文数字）")
        if not ok or not name.strip():
            return
        nick = name.strip()[:16]
        accounts.add({"name": nick, "uuid": offline_uuid(nick), "access_token": "",
                      "type": "offline"}, activate=True)
        cfg["username"] = nick
        cfg.save()
        self._fill()
        try:
            self.win.home.refresh_account()
            self.win.sidebar.refresh_user()
        except Exception:
            pass


class CrashDialog(QDialog):
    """崩溃分析：把日志翻成人话。"""

    def __init__(self, win, summary=None):
        super().__init__(win)
        self.setWindowTitle("游戏崩溃分析")
        self.resize(640, 520)
        self.setStyleSheet(f"QDialog{{background:{CARD};}}")
        summary = summary or crash.summarize()
        self.summary = summary
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(12)

        lay.addWidget(label("游戏没能正常启动", "H1"))
        sub = label("下面是根据崩溃报告 / 日志自动判定的原因，按从可能到次要排列", "Muted")
        sub.setWordWrap(True)
        lay.addWidget(sub)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        inner = QWidget()
        self.box = QVBoxLayout(inner)
        self.box.setContentsMargins(0, 0, 4, 0)
        self.box.setSpacing(10)
        scroll.setWidget(inner)
        lay.addWidget(scroll, 1)

        items = summary.get("items") or []
        if not items:
            self.box.addWidget(label("没有识别出明确原因，先看看日志尾部", "MutedSm"))
        for title, detail in items:
            card = Card()
            cv = QVBoxLayout(card)
            cv.setContentsMargins(16, 12, 16, 12)
            cv.setSpacing(3)
            cv.addWidget(label(title, "H3"))
            d = label(detail, "MutedSm")
            d.setWordWrap(True)
            cv.addWidget(d)
            self.box.addWidget(card)
        self.box.addStretch(1)

        if summary.get("path"):
            p = label("崩溃报告：" + summary["path"], "MutedSm")
            p.setWordWrap(True)
            lay.addWidget(p)

        row = QHBoxLayout()
        row.setSpacing(8)
        copy = QPushButton("复制摘要")
        copy.setObjectName("Ghost")
        copy.clicked.connect(self.copy_text)
        row.addWidget(copy)
        folder = QPushButton("  打开崩溃目录")
        folder.setObjectName("Ghost")
        folder.setIcon(make_icon("folder", "#E9558A", 15))
        folder.clicked.connect(lambda: crash.open_folder())
        row.addWidget(folder)
        row.addStretch(1)
        close = QPushButton("知道了")
        close.setObjectName("Primary")
        close.clicked.connect(self.accept)
        row.addWidget(close)
        lay.addLayout(row)

    def copy_text(self):
        lines = ["游戏崩溃分析"]
        for title, detail in (self.summary.get("items") or []):
            lines.append(f"- {title}：{detail}")
        if self.summary.get("path"):
            lines.append("报告：" + self.summary["path"])
        QGuiApplication.clipboard().setText("\n".join(lines))
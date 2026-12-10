"""外置登录对话框：LittleSkin / 自建 Yggdrasil 皮肤站（走 authlib-injector）。"""
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QVBoxLayout)

from core import accounts, authlib
from core.config import cfg, APP_TITLE

from .theme import Card, label
from .workers import run_job


class AuthlibLoginDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"{APP_TITLE} · 外置登录")
        self.setModal(True)
        self.setFixedWidth(520)
        self.account = None
        self._job = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.card = Card(radius=14, fill="#FFFFFF", border="#E9EDF3")
        outer.addWidget(self.card)
        body = QVBoxLayout(self.card)
        body.setContentsMargins(26, 22, 26, 22)
        body.setSpacing(12)

        head = QHBoxLayout()
        head.addWidget(label("外置登录（LittleSkin）", "H2"))
        head.addStretch(1)
        close = QPushButton("✕")
        close.setFixedSize(26, 26)
        close.setCursor(Qt.PointingHandCursor)
        close.setStyleSheet(
            "QPushButton{background:transparent; border:none; color:#98A2B3; font-size:13px;}"
            "QPushButton:hover{background:#F1F3F7; border-radius:13px; color:#1F2937;}"
        )
        close.clicked.connect(self.reject)
        head.addWidget(close)
        body.addLayout(head)

        tip = QLabel("用皮肤站账号登录，进游戏后由 authlib-injector 接管鉴权，"
                     "皮肤、披风都会自动同步。")
        tip.setWordWrap(True)
        tip.setStyleSheet("color:#5B6472; font-size:12.5px;")
        body.addWidget(tip)

        body.addWidget(label("皮肤站", "MutedSm"))
        self.site = QComboBox()
        self.site.setFixedHeight(36)
        for name, root in authlib.PRESETS:
            self.site.addItem(name if root else f"{name}（下面手填 API 地址）", root)
        self.site.setEditable(False)
        self.site.currentIndexChanged.connect(self._on_site)
        body.addWidget(self.site)

        self.root_edit = QLineEdit(authlib.DEFAULT_API_ROOT)
        self.root_edit.setPlaceholderText("https://littleskin.cn/api/yggdrasil")
        self.root_edit.setFixedHeight(36)
        self.root_lbl = label("API 地址（API Root）", "MutedSm")
        body.addWidget(self.root_lbl)
        body.addWidget(self.root_edit)

        self.user_edit = QLineEdit()
        self.user_edit.setPlaceholderText("LittleSkin 邮箱或角色名")
        self.user_edit.setFixedHeight(38)
        body.addWidget(self.user_edit)

        self.pwd_edit = QLineEdit()
        self.pwd_edit.setPlaceholderText("密码")
        self.pwd_edit.setEchoMode(QLineEdit.Password)
        self.pwd_edit.setFixedHeight(38)
        self.pwd_edit.returnPressed.connect(self._login)
        body.addWidget(self.pwd_edit)

        self.state = QLabel("")
        self.state.setWordWrap(True)
        self.state.setStyleSheet("color:#6B7684; font-size:11.5px;")
        body.addWidget(self.state)

        row = QHBoxLayout()
        row.setSpacing(10)
        reg = QPushButton("注册 / 皮肤站")
        reg.setObjectName("Ghost")
        reg.setCursor(Qt.PointingHandCursor)
        reg.clicked.connect(self._open_site)
        row.addWidget(reg)
        row.addStretch(1)
        self.ok_btn = QPushButton("登录")
        self.ok_btn.setObjectName("Primary")
        self.ok_btn.setCursor(Qt.PointingHandCursor)
        self.ok_btn.clicked.connect(self._login)
        row.addWidget(self.ok_btn)
        body.addLayout(row)

        note = QLabel("提示：第三方账号只能进外置登录（LittleSkin）的服务器，"
                      "进不了正版验证服；需要正版服务器请用微软登录。")
        note.setWordWrap(True)
        note.setStyleSheet("color:#98A2B3; font-size:11px;")
        body.addWidget(note)

        self._on_site(0)

    def _on_site(self, index):
        root = self.site.itemData(index) or ""
        custom = not root
        self.root_lbl.setVisible(custom)
        self.root_edit.setVisible(custom)
        if root:
            self.root_edit.setText(root)
        self.adjustSize()

    def _open_site(self):
        root = authlib.normalize_root(self.root_edit.text())
        base = root.split("/api/")[0]
        QDesktopServices.openUrl(QUrl(authlib.REGISTER_URL if "littleskin" in base else base))

    def _login(self):
        root = self.root_edit.text().strip()
        user = self.user_edit.text().strip()
        pwd = self.pwd_edit.text()
        if not user or not pwd:
            self.state.setText("请先填账号和密码")
            self.state.setStyleSheet("color:#C33F6F; font-size:11.5px;")
            return
        self.ok_btn.setEnabled(False)
        self.ok_btn.setText("登录中…")
        self.state.setText("正在向皮肤站验证账号…")
        self.state.setStyleSheet("color:#6B7684; font-size:11.5px;")

        job = run_job(lambda sig: authlib.login(root, user, pwd))
        self._job = job
        job.signals.done.connect(self._ok)
        job.signals.error.connect(self._fail)

    def _ok(self, acc):
        try:
            accounts.add(acc, activate=True)
            cfg["username"] = acc.get("name") or cfg.get("username")
            cfg.save()
        except Exception as e:  # noqa: BLE001
            self._fail(e)
            return
        self.account = acc
        self.accept()

    def _fail(self, msg):
        text = str(msg).splitlines()[0][:180]
        self.state.setText(text)
        self.state.setStyleSheet("color:#C33F6F; font-size:11.5px;")
        self.ok_btn.setEnabled(True)
        self.ok_btn.setText("登录")
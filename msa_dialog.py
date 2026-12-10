"""微软正版登录对话框：默认验证码（device code）流程，浏览器授权作为备选。"""
from PySide6.QtCore import QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QVBoxLayout)

from core import auth
from core.config import APP_TITLE

from .theme import Card, label
from .workers import run_job

PORTAL = "https://portal.azure.com/#blade/Microsoft_AAD_RegisteredApps/ApplicationsListBlade"
LINK_PAGE = "https://www.microsoft.com/link"


class _Bridge(QObject):
    code = Signal(dict)
    status = Signal(str)


class MSALoginDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"{APP_TITLE} · 登录 Minecraft")
        self.setModal(True)
        self.setFixedWidth(560)
        self._stop = False
        self._job = None
        self.account = None
        self._mode = "device"
        self._code_text = ""
        self.verify_uri = LINK_PAGE

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.card = Card(radius=14, fill="#FFFFFF", border="#E9EDF3")
        outer.addWidget(self.card)
        self.body = QVBoxLayout(self.card)
        self.body.setContentsMargins(28, 24, 28, 24)
        self.body.setSpacing(14)

        head = QHBoxLayout()
        head.addWidget(label("登录 Minecraft", "H2"))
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
        self.body.addLayout(head)

        if auth.client_id():
            self._build_login()
            QTimer.singleShot(120, self._start)
        else:
            self._build_setup()

    # -------------------------------------------------- 首次配置
    def _clear_body(self):
        while self.body.count() > 1:
            item = self.body.takeAt(1)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
            lay = item.layout()
            if lay is not None:
                while lay.count():
                    sub = lay.takeAt(0)
                    if sub.widget() is not None:
                        sub.widget().deleteLater()
                lay.deleteLater()
        self._retry = None

    def _build_setup(self):
        self._clear_body()
        tip = QLabel("微软没有开放通用登录入口，启动器需要一个自己的应用 ID。"
                     "在 Azure 门户免费建一个，只需做一次：")
        tip.setWordWrap(True)
        tip.setStyleSheet("color:#5B6472; font-size:12.5px;")
        self.body.addWidget(tip)

        steps = QLabel(
            "1. 打开 Azure 门户 → 应用注册 → 新注册，名称随意\n"
            "2. 账户类型选「仅个人 Microsoft 账户」\n"
            "3. 身份验证 → 允许公共客户端流：是\n"
            "4. 复制「应用程序(客户端) ID」粘贴到下面"
        )
        steps.setWordWrap(True)
        steps.setStyleSheet("color:#3F4753; font-size:12.5px; line-height:1.9;")
        self.body.addWidget(steps)

        self.cid_edit = QLineEdit()
        self.cid_edit.setPlaceholderText("粘贴客户端 ID")
        self.cid_edit.setFixedHeight(38)
        self.body.addWidget(self.cid_edit)

        row = QHBoxLayout()
        row.setSpacing(10)
        portal = QPushButton("打开 Azure 门户")
        portal.setObjectName("Ghost")
        portal.setCursor(Qt.PointingHandCursor)
        portal.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(PORTAL)))
        row.addWidget(portal)
        row.addStretch(1)
        ok = QPushButton("保存并登录")
        ok.setObjectName("Primary")
        ok.setCursor(Qt.PointingHandCursor)
        ok.clicked.connect(self._save_cid)
        row.addWidget(ok)
        self.body.addLayout(row)

        note = QLabel("客户端 ID 不是密码，只用来标识是哪个启动器在申请登录。")
        note.setWordWrap(True)
        note.setStyleSheet("color:#98A2B3; font-size:11px;")
        self.body.addWidget(note)
        self.adjustSize()

    def _save_cid(self):
        cid = self.cid_edit.text().strip()
        if len(cid) < 8:
            self.cid_edit.setFocus()
            self.cid_edit.setStyleSheet("QLineEdit{border:1px solid #E9558A;}")
            return
        auth.set_client_id(cid)
        self._build_login()
        self._start()

    # -------------------------------------------------- 登录中
    def _build_login(self):
        self._clear_body()
        self.state = QLabel("正在向微软申请验证码…")
        self.state.setWordWrap(True)
        self.state.setStyleSheet("color:#3F4753; font-size:13px;")
        self.body.addWidget(self.state)

        self.code = QLabel("— — —")
        self.code.setAlignment(Qt.AlignCenter)
        self.code.setStyleSheet(
            "background:#FBFCFE; border:1px solid #EFF2F7; border-radius:10px;"
            "color:#C33F6F; font-size:30px; font-weight:700; letter-spacing:6px;"
            "padding:16px 0;"
        )
        self.body.addWidget(self.code)

        self.hint = QLabel(
            f"如果网络环境不佳，网页可能一直加载不出来，届时请使用加速器或 VPN 改善网络环境。\n"
            f"你也可以用其他设备打开 {LINK_PAGE} 并输入上述代码。"
        )
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet("color:#6B7684; font-size:11.5px; line-height:1.8;")
        self.body.addWidget(self.hint)

        row = QHBoxLayout()
        row.setSpacing(10)
        self.open_btn = QPushButton("重新打开网页")
        self.open_btn.setObjectName("Primary")
        self.open_btn.setCursor(Qt.PointingHandCursor)
        self.open_btn.clicked.connect(self._reopen)
        row.addWidget(self.open_btn)

        self.copy_btn = QPushButton("复制代码")
        self.copy_btn.setObjectName("Ghost")
        self.copy_btn.setCursor(Qt.PointingHandCursor)
        self.copy_btn.clicked.connect(self._copy)
        row.addWidget(self.copy_btn)
        row.addStretch(1)
        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.setObjectName("Ghost")
        self.cancel_btn.setCursor(Qt.PointingHandCursor)
        self.cancel_btn.clicked.connect(self._cancel)
        row.addWidget(self.cancel_btn)
        self.body.addLayout(row)

        foot = QHBoxLayout()
        self.switch_btn = QPushButton(
            "改用验证码登录" if self._mode == "browser" else "改用浏览器授权登录")
        self.switch_btn.setCursor(Qt.PointingHandCursor)
        self.switch_btn.setStyleSheet(
            "QPushButton{background:transparent; border:none; color:#8B95A3; font-size:11px;"
            "text-align:left;} QPushButton:hover{color:#C33F6F;}"
        )
        self.switch_btn.clicked.connect(self._toggle_mode)
        foot.addWidget(self.switch_btn)
        foot.addStretch(1)
        self.body.addLayout(foot)

    def _start(self):
        self._bridge = _Bridge(self)
        self._bridge.code.connect(self._on_code)
        self._bridge.status.connect(self._on_status)

        if self._mode == "browser":
            def work(sig):
                return auth.login_browser(
                    on_status=lambda t: self._bridge.status.emit(t),
                    should_stop=lambda: self._stop,
                    open_browser=lambda u: QDesktopServices.openUrl(QUrl(u)),
                )
        else:
            def work(sig):
                return auth.login(
                    on_code=lambda info: self._bridge.code.emit(info),
                    on_status=lambda t: self._bridge.status.emit(t),
                    should_stop=lambda: self._stop,
                )

        self._job = run_job(work)
        self._job.signals.done.connect(self._on_ok)
        self._job.signals.error.connect(self._on_error)

    def _on_code(self, info):
        self.verify_uri = info.get("verification_uri") or LINK_PAGE
        self._code_text = info.get("user_code", "")
        self.code.setText(self._code_text)
        self.state.setText(f"登录网页将自动开启，请在网页中输入 {self._code_text}（已自动复制）。")
        self.hint.setText(
            f"如果网络环境不佳，网页可能一直加载不出来，届时请使用加速器或 VPN 改善网络环境。\n"
            f"你也可以用其他设备打开 {self.verify_uri} 并输入上述代码。"
        )
        self.open_btn.setText("重新打开网页")
        self.copy_btn.setVisible(True)
        QGuiApplication.clipboard().setText(self._code_text)
        QDesktopServices.openUrl(QUrl(self.verify_uri))

    def _copy(self):
        QGuiApplication.clipboard().setText(self._code_text)
        self.copy_btn.setText("已复制")
        QTimer.singleShot(1500, lambda: self.copy_btn.setText("复制代码"))

    def _reopen(self):
        if self._mode == "device":
            QDesktopServices.openUrl(QUrl(self.verify_uri))
        else:
            self._restart("browser")

    def _toggle_mode(self):
        self._restart("browser" if self._mode == "device" else "device")

    def _restart(self, mode):
        self._stop = True
        self._stop = False
        self._mode = mode
        self._code_text = ""
        self.code.setText("— — —")
        self.copy_btn.setVisible(mode == "device")
        self.switch_btn.setText(
            "改用验证码登录" if mode == "browser" else "改用浏览器授权登录")
        if mode == "browser":
            self.state.setText("正在打开浏览器…")
            self.hint.setText("登录成功后会自动回到这里，不需要手动复制任何东西。")
            self.open_btn.setText("重新打开浏览器")
        else:
            self.state.setText("正在向微软申请验证码…")
            self.hint.setText(
                f"如果网络环境不佳，网页可能一直加载不出来，届时请使用加速器或 VPN 改善网络环境。\n"
                f"你也可以用其他设备打开 {LINK_PAGE} 并输入上述代码。"
            )
            self.open_btn.setText("重新打开网页")
        self._start()

    def _on_ok(self, account):
        self.account = account
        self.accept()

    def _on_status(self, text):
        if not hasattr(self, "state") or self._code_text:
            return
        self.state.setText(text)

    def _on_error(self, msg):
        if self._stop or not hasattr(self, "state"):
            return
        text = str(msg).splitlines()[0][:180]
        self.state.setText(text)
        self.state.setStyleSheet("color:#C33F6F; font-size:13px;")
        self.code.setVisible(False)
        self.hint.setText("可以重试，或检查客户端 ID 是否正确。")
        self.copy_btn.setVisible(False)
        self.cancel_btn.setText("关闭")
        if not getattr(self, "_retry", None):
            retry = QPushButton("重新填写客户端 ID")
            retry.setCursor(Qt.PointingHandCursor)
            retry.setStyleSheet(
                "QPushButton{background:transparent; border:none; color:#8B95A3; font-size:11px;"
                "text-align:left;} QPushButton:hover{color:#C33F6F;}"
            )
            retry.clicked.connect(self._reset_client_id)
            self.body.insertWidget(self.body.count() - 2, retry)
            self._retry = retry
        self.adjustSize()

    def _reset_client_id(self):
        auth.set_client_id("")
        self._stop = True
        self._build_setup()

    def _cancel(self):
        self._stop = True
        self.cancel_btn.setText("取消中…")
        if not self.account:
            QTimer.singleShot(400, self.reject)

    def reject(self):
        self._stop = True
        super().reject()
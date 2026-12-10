"""JiaMC 账号登录 / 注册对话框（走自建 VPS 的 PHP 接口）。"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QButtonGroup, QDialog, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QVBoxLayout)

from core import account
from .theme import make_icon
from .workers import run_job


class SiteAccountDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.mode = "login"
        self.job = None
        self.setWindowTitle("JiaMC 账号")
        self.setModal(True)
        self.setFixedWidth(360)
        self.setStyleSheet("QDialog{background:#FFFFFF; border-radius:12px;}")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 18, 22, 18)
        lay.setSpacing(10)

        title = QLabel("JiaMC 账号")
        title.setStyleSheet("font-size:17px; font-weight:800;")
        lay.addWidget(title)
        self.sub = QLabel("登录后可以同步配置、接收公告；密码只走你自己的服务器。")
        self.sub.setWordWrap(True)
        self.sub.setStyleSheet("color:#98A2B3; font-size:11.5px;")
        lay.addWidget(self.sub)

        tabs = QHBoxLayout()
        tabs.setSpacing(6)
        self.tabs = QButtonGroup(self)
        self.tabs.setExclusive(True)
        self.tab_login = QPushButton("登录")
        self.tab_reg = QPushButton("注册")
        for i, b in enumerate((self.tab_login, self.tab_reg)):
            b.setObjectName("Tab")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            self.tabs.addButton(b, i)
            tabs.addWidget(b)
        tabs.addStretch(1)
        lay.addLayout(tabs)

        self.user = QLineEdit()
        self.user.setPlaceholderText("用户名 / 游戏 ID")
        self.user.setMinimumHeight(34)
        lay.addWidget(self.user)
        self.pwd = QLineEdit()
        self.pwd.setPlaceholderText("密码")
        self.pwd.setEchoMode(QLineEdit.Password)
        self.pwd.setMinimumHeight(34)
        lay.addWidget(self.pwd)
        self.email = QLineEdit()
        self.email.setPlaceholderText("邮箱（选填，找回账号用）")
        self.email.setMinimumHeight(34)
        self.email.setVisible(False)
        lay.addWidget(self.email)

        self.state = QLabel("")
        self.state.setWordWrap(True)
        self.state.setStyleSheet("color:#98A2B3; font-size:11.5px;")
        lay.addWidget(self.state)

        btns = QHBoxLayout()
        btns.setSpacing(8)
        btns.addStretch(1)
        self.go = QPushButton("  登录")
        self.go.setObjectName("Primary")
        self.go.setIcon(make_icon("user", "#FFFFFF", 15))
        self.go.setCursor(Qt.PointingHandCursor)
        self.go.setMinimumHeight(34)
        self.go.clicked.connect(self.submit)
        btns.addWidget(self.go)
        cancel = QPushButton("取消")
        cancel.setObjectName("Ghost")
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        btns.addWidget(cancel)
        lay.addLayout(btns)

        self.tab_login.clicked.connect(lambda: self.set_mode("login"))
        self.tab_reg.clicked.connect(lambda: self.set_mode("reg"))
        self.tab_login.setChecked(True)
        self.pwd.returnPressed.connect(self.submit)

        if account.is_logged_in():
            self.state.setText(
                f"当前已登录：{account.current().get('username')}（重新登录会顶掉旧 token）")

    def set_mode(self, mode):
        self.mode = mode
        self.email.setVisible(mode == "reg")
        self.go.setText("  注册并登录" if mode == "reg" else "  登录")
        self.sub.setText(
            "注册只需要用户名和密码，账号存在你自己的 VPS 上。"
            if mode == "reg" else
            "登录后可以同步配置、接收公告；密码只走你自己的服务器。")

    def submit(self):
        if self.job is not None:
            return
        u = self.user.text().strip()
        p = self.pwd.text().strip()
        if not u or not p:
            self.state.setText("用户名和密码都得填")
            return
        if self.mode == "reg" and len(p) < 6:
            self.state.setText("密码至少 6 位")
            return
        self.state.setText("正在连接服务器…")
        self.go.setEnabled(False)
        email = self.email.text().strip()
        if self.mode == "reg":
            def fn(_sig, u=u, p=p, email=email):
                return account.register(u, p, email)
        else:
            def fn(_sig, u=u, p=p):
                return account.login(u, p)
        self.job = run_job(fn)
        self.job.signals.done.connect(self._done)
        self.job.signals.error.connect(self._err)

    def _done(self, res):
        self.job = None
        self.go.setEnabled(True)
        res = res or {}
        if res.get("ok"):
            self.accept()
        else:
            self.state.setText("失败：" + str(res.get("error") or "服务器拒绝了这次请求"))

    def _err(self, msg):
        self.job = None
        self.go.setEnabled(True)
        self.state.setText("网络错误：" + str(msg))

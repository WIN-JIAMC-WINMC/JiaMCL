"""网易云登录弹窗：扫码 + Cookie 两种方式，登录成功自动关闭。"""
import tempfile
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QPlainTextEdit,
                               QPushButton, QTabWidget, QVBoxLayout, QWidget)

from core import netease

from . import theme as _theme
from .workers import run_job


class NeteaseLoginDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.nickname = ""
        self.qr_key = ""
        self._jobs = []
        self._ticks = 0
        self.setWindowTitle("网易云音乐登录")
        self.resize(620, 430)
        self.setStyleSheet("#NELogin{background:#FFFFFF;}")

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 14)
        root.setSpacing(10)

        tabs = QTabWidget()
        root.addWidget(tabs, 1)

        # ---- 扫码 ----
        qr_page = QWidget()
        ql = QVBoxLayout(qr_page)
        ql.setContentsMargins(20, 16, 20, 10)
        ql.setSpacing(10)
        self.qr_img = QLabel("正在申请二维码…")
        self.qr_img.setFixedSize(200, 200)
        self.qr_img.setAlignment(Qt.AlignCenter)
        self.qr_img.setStyleSheet("border:1px solid #EEF1F6; border-radius:12px;")
        ql.addWidget(self.qr_img, 0, Qt.AlignHCenter)
        self.tip = QLabel("用网易云音乐 App 扫码")
        self.tip.setAlignment(Qt.AlignCenter)
        self.tip.setStyleSheet("color:#8B95A3; font-size:12px;")
        ql.addWidget(self.tip)
        re = QPushButton("换一张二维码")
        re.setCursor(Qt.PointingHandCursor)
        re.setFixedHeight(30)
        re.clicked.connect(self.load_qr)
        ql.addWidget(re, 0, Qt.AlignHCenter)
        ql.addStretch(1)
        tabs.addTab(qr_page, "扫码登录")

        # ---- Cookie ----
        ck_page = QWidget()
        cl = QVBoxLayout(ck_page)
        cl.setContentsMargins(20, 16, 20, 12)
        cl.setSpacing(8)
        cl.addWidget(QLabel("扫码一直确认不回来时用这个，能 100% 登录："))
        cl.addWidget(QLabel("1. 浏览器登录 music.163.com\n"
                            "2. F12 → Console 粘贴 document.cookie 回车，复制结果\n"
                            "3. 粘到下面点登录；Netscape cookies.txt 也支持"))
        self.cookie_box = QPlainTextEdit()
        self.cookie_box.setPlaceholderText("MUSIC_U=...; __csrf=...")
        cl.addWidget(self.cookie_box, 1)
        self.ck_tip = QLabel("")
        self.ck_tip.setStyleSheet("color:#8B95A3; font-size:12px;")
        cl.addWidget(self.ck_tip)
        ck_btn = QPushButton("用这个 Cookie 登录")
        ck_btn.setObjectName("Primary")
        ck_btn.setFixedHeight(34)
        ck_btn.clicked.connect(self.login_by_cookie)
        cl.addWidget(ck_btn, 0, Qt.AlignRight)
        tabs.addTab(ck_page, "Cookie 登录")

        self._poll = QTimer(self)
        self._poll.setInterval(2000)
        self._poll.timeout.connect(self._check)

        self._qr_file = Path(tempfile.gettempdir()) / "jiamcl_ne_qr.png"
        QTimer.singleShot(0, self.load_qr)

    # ---------------- 二维码
    def load_qr(self):
        self._poll.stop()
        self._ticks = 0
        self.qr_img.setText("正在申请二维码…")
        self.tip.setText("用网易云音乐 App 扫码")

        def work(_sig):
            key, url = netease.qr_new()
            import qrcode

            img = qrcode.make(url)
            img.save(str(self._qr_file))
            return key

        job = run_job(work)
        self._jobs.append(job)
        job.signals.done.connect(self._qr_ready)
        job.signals.error.connect(lambda e: self.tip.setText("二维码申请失败：%s" % e))

    def _qr_ready(self, key):
        self.qr_key = key
        pm = QPixmap(str(self._qr_file))
        if not pm.isNull():
            self.qr_img.setPixmap(pm.scaled(196, 196, Qt.KeepAspectRatio,
                                            Qt.SmoothTransformation))
        self.qr_img.setText("")
        self.tip.setText("等待扫码…")
        self._poll.start()

    def _check(self):
        key = self.qr_key
        if not key:
            return

        def work(_sig):
            try:
                qr = netease.qr_check(key)
            except Exception as e:  # noqa: BLE001
                qr = {"code": -1, "message": str(e)}
            nick = ""
            try:
                nick = (netease.user_info() or {}).get("nickname") or ""
            except Exception:
                pass
            return {"qr": qr, "nickname": nick}

        job = run_job(work)
        self._jobs.append(job)
        job.signals.done.connect(self._on_state)
        job.signals.error.connect(lambda _m: None)

    def _on_state(self, r):
        if not isinstance(r, dict):
            return
        qr = r.get("qr") or {}
        code = int(qr.get("code") or 0)
        nick = r.get("nickname") or ""
        if nick:
            self._finish(nick)
            return
        if code == 800:
            self._poll.stop()
            self.tip.setText("二维码过期了，点「换一张二维码」")
        elif code == 801:
            self.tip.setText("等待扫码…")
        elif code == 802:
            self._ticks += 1
            self.tip.setText("已扫码，请在手机上点「确认登录」" if self._ticks < 25
                             else "确认后没反应？换下方 Cookie 登录最快")
        elif code == 803:
            self._finish(qr.get("nickname") or "")

    def _finish(self, nick):
        self._poll.stop()
        self.nickname = nick or "已登录"
        self.accept()

    # ---------------- Cookie
    def login_by_cookie(self):
        raw = self.cookie_box.toPlainText().strip()
        if not raw:
            self.ck_tip.setText("先粘贴 Cookie")
            return
        self.ck_tip.setText("校验中…")

        def work(_sig):
            return netease.login_cookie(raw)

        job = run_job(work)
        self._jobs.append(job)
        job.signals.done.connect(self._ck_done)
        job.signals.error.connect(lambda e: self.ck_tip.setText("登录失败：%s" % str(e)[:70]))

    def _ck_done(self, info):
        nick = (info or {}).get("nickname") or ""
        if nick:
            self._finish(nick)
        else:
            self.ck_tip.setText("Cookie 无效或已过期，重新复制一份")

    def closeEvent(self, event):  # noqa: N802
        self._poll.stop()
        super().closeEvent(event)

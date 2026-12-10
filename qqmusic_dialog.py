"""QQ 音乐扫码登录对话框：QQ 扫码 / 微信扫码，两种方式共用一套轮询线程。"""
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QButtonGroup, QDialog, QHBoxLayout, QLabel,
                               QPushButton, QVBoxLayout)

from .theme import PRIMARY_DARK, label, make_icon

SUBTITLES = {
    "qq": "用手机 QQ 或 QQ 音乐 App 扫下方二维码；登录后能听会员歌曲和自己的歌单。",
    "wx": "用手机微信扫下方二维码；微信与 QQ 的音乐权益不互通，会员歌曲要看你微信账号的权益。",
}


class QRThread(QThread):
    qr_image = Signal(bytes)
    status = Signal(str, str)
    success = Signal()
    expire = Signal()

    def __init__(self, driver, parent=None):
        super().__init__(parent)
        self.driver = driver
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        try:
            png = self.driver.fetch_qr()
        except Exception as e:  # noqa: BLE001
            self.status.emit("-1", f"取二维码失败：{e}")
            return
        if not png:
            self.status.emit("-1", "服务器没有返回二维码")
            return
        self.qr_image.emit(png)
        self.status.emit("66", "二维码未失效")
        while not self._stop:
            if self._stop:
                return
            try:
                code, _url, msg = self.driver.poll()
            except Exception as e:  # noqa: BLE001
                self.status.emit("-1", f"网络异常：{e}")
                self.msleep(1500)
                continue
            self.status.emit(code, msg)
            if code == "0":
                self.success.emit()
                return
            if code in ("65", "-2"):
                self.expire.emit()
                return
            if code != "-1":
                self.msleep(4000)
            else:
                self.msleep(1500)
        self.expire.emit()


class QRLoginDialog(QDialog):
    def __init__(self, parent, qq, mode="qq"):
        super().__init__(parent)
        self.qq = qq
        self.driver = None
        self.worker = None
        self._pix = None
        self.mode = mode

        self.setWindowTitle("扫码登录 QQ 音乐")
        self.setModal(True)
        self.setFixedWidth(346)
        self.setMinimumHeight(468)
        self.setStyleSheet("QDialog{background:#FFFFFF; border-radius:12px;}")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 16, 22, 16)
        lay.setSpacing(10)

        self.title = label("扫码登录 QQ 音乐", "H2")
        lay.addWidget(self.title)
        self.sub = label(SUBTITLES.get(mode, SUBTITLES["qq"]), "MutedSm", wrap=True)
        lay.addWidget(self.sub)

        tabs = QHBoxLayout()
        tabs.setSpacing(6)
        self.tabs = QButtonGroup(self)
        self.tabs.setExclusive(True)
        self.tab_qq = QPushButton("QQ 扫码")
        self.tab_wx = QPushButton("微信扫码")
        for i, b in enumerate((self.tab_qq, self.tab_wx)):
            b.setObjectName("Tab")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            self.tabs.addButton(b, i)
            tabs.addWidget(b)
        tabs.addStretch(1)
        lay.addLayout(tabs)

        self.qr_label = QLabel("二维码加载中…")
        self.qr_label.setAlignment(Qt.AlignCenter)
        self.qr_label.setFixedSize(216, 216)
        self.qr_label.setStyleSheet(
            "border:1px solid #EFF2F7; border-radius:10px; color:#98A2B3; font-size:12px;")
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.qr_label)
        row.addStretch(1)
        lay.addLayout(row)

        self.state_label = QLabel("正在获取二维码…")
        self.state_label.setAlignment(Qt.AlignCenter)
        self.state_label.setStyleSheet("color:#6B7280; font-size:12px;")
        self.state_label.setWordWrap(True)
        lay.addWidget(self.state_label)

        btns = QHBoxLayout()
        btns.setSpacing(8)
        btns.addStretch(1)
        self.refresh_btn = QPushButton("  刷新二维码")
        self.refresh_btn.setObjectName("Ghost")
        self.refresh_btn.setIcon(make_icon("refresh", PRIMARY_DARK, 15))
        self.refresh_btn.setCursor(Qt.PointingHandCursor)
        self.refresh_btn.clicked.connect(self.start)
        btns.addWidget(self.refresh_btn)
        cancel = QPushButton("取消")
        cancel.setObjectName("Ghost")
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        btns.addWidget(cancel)
        lay.addLayout(btns)

        self.tab_qq.clicked.connect(lambda: self.set_mode("qq"))
        self.tab_wx.clicked.connect(lambda: self.set_mode("wx"))
        (getattr(self, "tab_wx") if mode == "wx" else self.tab_qq).setChecked(True)
        self.start()

    # ------------------------------------------------------------------
    def make_driver(self):
        if self.mode == "wx":
            from core.wechat import WeChatLogin

            return WeChatLogin(self.qq)
        return self.qq

    def set_mode(self, mode):
        if mode == self.mode:
            return
        self.mode = mode
        self.sub.setText(SUBTITLES.get(mode, SUBTITLES["qq"]))
        self.start()

    def start(self):
        self.stop_worker()
        self.qr_label.setText("二维码加载中…")
        self.qr_label.setPixmap(QPixmap())
        self.state_label.setText("正在获取二维码…")
        self.driver = self.make_driver()
        self.worker = QRThread(self.driver, self)
        self.worker.qr_image.connect(self._on_image)
        self.worker.status.connect(self._on_status)
        self.worker.success.connect(self._on_success)
        self.worker.expire.connect(self._on_expire)
        self.worker.start()

    def stop_worker(self):
        if self.worker is not None:
            self.worker.stop()
            self.worker.wait(1200)
            self.worker = None

    def _on_image(self, data):
        pm = QPixmap()
        if pm.loadFromData(data):
            self._pix = pm
            self.qr_label.setPixmap(
                pm.scaled(200, 200, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            self.state_label.setText("请用手机扫码")

    def _on_status(self, code, msg):
        texts = {"66": "等待扫码…", "67": "已扫码，请在手机上点确认",
                 "0": "登录成功", "65": "二维码已失效，请刷新"}
        self.state_label.setText(texts.get(code, msg or code))
        if code == "-2":
            self.state_label.setText(msg or "授权失败，请刷新重试")

    def _on_success(self):
        self.stop_worker()
        self.accept()

    def _on_expire(self):
        self.stop_worker()

    def closeEvent(self, event):  # noqa: N802
        self.stop_worker()
        super().closeEvent(event)

    def reject(self):
        self.stop_worker()
        super().reject()

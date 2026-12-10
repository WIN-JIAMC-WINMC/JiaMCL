"""AI 助手对话框：聊天 / 翻译模组英文 / 启动排错。"""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QScrollArea, QSizeGrip, QVBoxLayout, QWidget)

from core import ai

from . import theme as _theme
from .theme import label, make_icon
from .ai_dot import asset_path
from .workers import run_job

PRESETS = [
    ("启动报错怎么办？", "启动报错怎么办？"),
    ("Java 版本选哪个？", "Minecraft 各个版本分别该用哪个 Java 版本？简短回答"),
    ("内存该给多少？", "8G 内存的电脑玩 Minecraft 应该给游戏分配多少内存？"),
]


class Bubble(QWidget):
    """一条消息气泡。"""

    def __init__(self, text, mine=False):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(4, 2, 4, 2)
        lab = QLabel(text)
        lab.setWordWrap(True)
        lab.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lab.setMaximumWidth(430)
        if mine:
            lab.setStyleSheet(
                "background:%s; color:#FFFFFF; border-radius:12px; padding:9px 12px;"
                "font-size:13px;" % _theme.PRIMARY
            )
            lay.addStretch(1)
            lay.addWidget(lab)
        else:
            lab.setStyleSheet(
                "background:#F4F6FA; color:#2B3440; border-radius:12px; padding:9px 12px;"
                "font-size:13px;"
            )
            lay.addWidget(lab)
            lay.addStretch(1)


class AIAssistantDialog(QDialog):
    def __init__(self, win, seed_text=""):
        super().__init__(win)
        self.win = win
        self.history = []
        self._jobs = []   # 保住 job 引用，否则线程信号对象会被 GC 掉
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(560, 620)
        self._drag = None

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)

        shell = QWidget()
        shell.setObjectName("AIShell")
        shell.setStyleSheet(
            "#AIShell{background:#FFFFFF; border-radius:16px; border:1px solid #E6EAF2;}")
        sv = QVBoxLayout(shell)
        sv.setContentsMargins(0, 0, 0, 0)
        sv.setSpacing(0)

        # 顶栏
        head = QWidget()
        head.setFixedHeight(52)
        head.setObjectName("AIHead")
        head.setStyleSheet(
            "#AIHead{background:transparent; border-bottom:1px solid #EFF2F7;"
            "border-top-left-radius:16px; border-top-right-radius:16px;}")
        hl = QHBoxLayout(head)
        hl.setContentsMargins(18, 0, 12, 0)
        hl.setSpacing(8)
        logo = QLabel()
        logo.setStyleSheet("background:transparent; border:none;")
        _pm = QPixmap(asset_path("ai_avatar.png"))
        if not _pm.isNull():
            logo.setPixmap(_pm.scaled(24, 24, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            logo.setPixmap(make_icon("ai", _theme.PRIMARY_DARK, 18).pixmap(18, 18))
        hl.addWidget(logo)
        t = QLabel("AI 助手")
        t.setStyleSheet(
            "font-size:15px; font-weight:800; color:%s;" % _theme.PRIMARY_DARK)
        hl.addWidget(t)
        hv = label("免 Key · 内置", "MutedSm")
        hl.addWidget(hv)
        hl.addStretch(1)
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(28, 28)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setStyleSheet(
            "QPushButton{border:none; border-radius:14px; color:#98A2B3; font-size:13px;}"
            "QPushButton:hover{background:#F1F3F7;}")
        close_btn.clicked.connect(self.reject)
        hl.addWidget(close_btn)
        sv.addWidget(head)
        head.mousePressEvent = self._head_press
        head.mouseMoveEvent = self._head_move

        # 消息区
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setStyleSheet("QScrollArea{border:none; background:transparent;}")
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.box = QWidget()
        self.box.setStyleSheet("background:transparent;")
        self.box_lay = QVBoxLayout(self.box)
        self.box_lay.setContentsMargins(14, 14, 14, 14)
        self.box_lay.setSpacing(6)
        self.box_lay.addStretch(1)
        area.setWidget(self.box)
        sv.addWidget(area, 1)
        self.area = area

        # 快捷问题
        quick = QHBoxLayout()
        quick.setContentsMargins(14, 0, 14, 0)
        quick.setSpacing(8)
        for text, ask_text in PRESETS:
            b = QPushButton(text)
            b.setObjectName("Ghost")
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedHeight(28)
            b.setStyleSheet(
                "QPushButton{background:#F4F6FA; border:1px solid #E6EAF2;"
                "border-radius:14px; padding:0 10px; font-size:12px; color:#5B6675;}"
                "QPushButton:hover{background:#EDF1F8;}")
            b.clicked.connect(lambda _=False, q=ask_text: self.send(q))
            quick.addWidget(b)
        quick.addStretch(1)
        sv.addLayout(quick)

        # 输入区
        bar = QHBoxLayout()
        bar.setContentsMargins(14, 10, 14, 14)
        bar.setSpacing(8)
        self.input = QLineEdit()
        self.input.setPlaceholderText("问点什么…（例如：Fabric 和 Forge 有什么区别）")
        self.input.setFixedHeight(38)
        self.input.setStyleSheet(
            "QLineEdit{background:#F7F9FC; border:1px solid #E6EAF2; border-radius:11px;"
            "padding:0 12px; font-size:13px;}"
            "QLineEdit:focus{border:1px solid %s;}" % _theme.PRIMARY)
        self.input.returnPressed.connect(self.send)
        bar.addWidget(self.input, 1)
        self.send_btn = QPushButton("发送")
        self.send_btn.setObjectName("AISend")
        self.send_btn.setCursor(Qt.PointingHandCursor)
        self.send_btn.setFixedHeight(38)
        self.send_btn.setFixedWidth(72)
        self.send_btn.setAutoDefault(False)
        self.send_btn.setDefault(False)
        self.send_btn.setStyleSheet(
            "QPushButton{background:%s; color:#FFFFFF; border:none; border-radius:11px;"
            "font-size:13px; font-weight:700;}"
            "QPushButton:hover{background:%s;}"
            "QPushButton:disabled{background:#E8ECF3; color:#98A2B3;}"
            % (_theme.PRIMARY, _theme.PRIMARY_DARK))
        self.send_btn.clicked.connect(self.send)
        bar.addWidget(self.send_btn)
        sv.addLayout(bar)

        root.addWidget(shell)
        QSizeGrip(self).setVisible(False)

        self.bubble(("你好！我是 JiaMCL 内置的 AI 助手。可以陪你聊天、"
                     "翻译模组页的英文、也能帮你排查启动问题。直接问就行。"), mine=False)
        if seed_text:
            QTimer.singleShot(200, lambda: self.send(seed_text))

    def keyPressEvent(self, event):  # noqa: N802
        # 回车只交给输入框处理，避免 QDialog 把 Enter 当成默认按钮/关闭动作
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            if self.input.hasFocus():
                self.send()
            event.accept()
            return
        super().keyPressEvent(event)

    # 拖动
    def _head_press(self, event):
        if event.button() == Qt.LeftButton:
            self._drag = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def _head_move(self, event):
        if self._drag is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag)

    def bubble(self, text, mine=False):
        item = Bubble(text, mine)
        self.box_lay.insertWidget(self.box_lay.count() - 1, item)
        QTimer.singleShot(0, self._scroll_end)

    def _scroll_end(self):
        bar = self.area.verticalScrollBar()
        bar.setValue(bar.maximum())

    def busy(self, on):
        self.send_btn.setEnabled(not on)
        self.send_btn.setText("发送中" if on else "发送")
        self.input.setEnabled(not on)

    def send(self, text=None):
        q = (text if isinstance(text, str) else self.input.text()).strip()
        if not q:
            return
        self.input.clear()
        self.bubble(q, mine=True)
        self.history.append(("用户", q))

        # 先看是不是「操作启动器」的指令，命中就直接执行，不走网络
        try:
            win = self.parent()
            if win is not None and hasattr(win, "ai_action"):
                handled, reply = win.ai_action(q)
                if handled:
                    self.history.append(("助手", reply))
                    self.bubble(reply, mine=False)
                    self.busy(False)
                    return
        except Exception:
            pass

        self.busy(True)
        hist = list(self.history[-8:])

        def work(sig):
            return ai.chat(hist, q)

        job = run_job(work)
        self._jobs.append(job)
        while len(self._jobs) > 12:
            self._jobs.pop(0)
        def _timeout():
            if self.send_btn.text() == '发送中':
                self._on_reply_server({'ok': True, 'text': '这次等太久没回应（网络或接口忙），重新发一次试试。'})

        self._watchdog = QTimer(self)
        self._watchdog.setSingleShot(True)
        self._watchdog.timeout.connect(_timeout)
        self._watchdog.start(25000)

        job.signals.done.connect(self._on_reply_server)  # noqa: SLF001
        job.signals.error.connect(lambda m: self._on_reply_server({"ok": False, "error": m}))

    def _on_reply_server(self, res):
        try:
            self._watchdog.stop()
        except Exception:
            pass
        self.busy(False)
        if res.get("ok"):
            txt = res.get("text", "")
            self.history.append(("助手", txt))
            self.bubble(txt, mine=False)
        else:
            self.bubble("AI 暂时连不上（%s）。检查下网络/代理再试，"
                        "或者直接问我本地能答的（比如 Java 版本怎么选）。"
                        % str(res.get("error", ""))[:80], mine=False)

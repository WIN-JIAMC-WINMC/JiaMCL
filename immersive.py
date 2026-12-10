"""沉浸式播放：盖住整个启动器窗口。

左边歌名 + 封面 + 进度，右边滚动歌词（当前句高亮并自动居中）。
"""
from PySide6.QtCore import (QEasingCurve, QEvent, QPropertyAnimation, QRectF,
                            Qt, QTimer)
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QPushButton, QScrollArea,
                               QSizePolicy, QSlider, QVBoxLayout, QWidget)

try:
    from PySide6.QtMultimedia import QMediaPlayer
except Exception:
    QMediaPlayer = None

from . import theme as _theme
from .theme import PRIMARY, icon_button, make_icon


def _rounded(pm: QPixmap, radius: int) -> QPixmap:
    if pm.isNull():
        return pm
    out = QPixmap(pm.size())
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(QRectF(out.rect()), radius, radius)
    p.setClipPath(path)
    p.drawPixmap(0, 0, pm)
    p.end()
    return out


def _fmt(ms) -> str:
    try:
        s = int(ms) // 1000
    except Exception:
        s = 0
    return f"{s // 60}:{s % 60:02d}"


class ImmersivePlayer(QWidget):
    def __init__(self, win, page):
        super().__init__(win)
        self.win = win
        self.page = page
        self.lyrics = []
        self._cur_line = -1
        self._dragging = False
        self._anim = None
        self.setObjectName("Immersive")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setStyleSheet(
            "#Immersive{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,"
            "stop:0 #101725, stop:0.55 #172033, stop:1 #0E1520);"
            "border-radius:0px;}"
            "QLabel{color:#E9EEF6;}")

        root = QHBoxLayout(self)
        root.setContentsMargins(52, 36, 40, 32)
        root.setSpacing(34)

        # ---------------- 左：封面 + 信息
        left = QVBoxLayout()
        left.setSpacing(12)
        left.setAlignment(Qt.AlignVCenter)

        self.cover = QLabel()
        self.cover.setFixedSize(300, 300)
        self.cover.setAlignment(Qt.AlignCenter)
        self.cover.setStyleSheet("background:#20293A; border-radius:16px;")
        left.addWidget(self.cover)

        self.title = QLabel("未在播放")
        self.title.setStyleSheet("font-size:26px; font-weight:700; color:#FFFFFF;")
        self.title.setWordWrap(True)
        left.addWidget(self.title)

        self.meta = QLabel("")
        self.meta.setStyleSheet("font-size:13px; color:#96A3B8;")
        left.addWidget(self.meta)

        left.addSpacing(10)
        ctrl = QHBoxLayout()
        ctrl.setSpacing(14)
        self.prev_btn = icon_button("prev", "#FFFFFF", 18, "", "Soft")
        self.prev_btn.setFixedSize(44, 44)
        self.play_btn = icon_button("play", "#FFFFFF", 22, "", "Soft")
        self.play_btn.setFixedSize(58, 58)
        self.next_btn = icon_button("next", "#FFFFFF", 18, "", "Soft")
        self.next_btn.setFixedSize(44, 44)
        for b in (self.prev_btn, self.play_btn, self.next_btn):
            b.setStyleSheet("QPushButton{background:rgba(255,255,255,26);"
                            "border:none; border-radius:10px;}")
            ctrl.addWidget(b)
        self.mode_btn = QPushButton("列表循环")
        self.mode_btn.setCursor(Qt.PointingHandCursor)
        self.mode_btn.setStyleSheet(
            "QPushButton{color:#D8E1F0; background:rgba(255,255,255,16);"
            "border:none; border-radius:10px; padding:8px 12px; font-size:12px;}")
        ctrl.addWidget(self.mode_btn)
        ctrl.addStretch(1)
        left.addLayout(ctrl)

        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, 1000)
        self.slider.setFixedHeight(18)
        left.addWidget(self.slider)

        trow = QHBoxLayout()
        self.t_cur = QLabel("0:00")
        self.t_dur = QLabel("0:00")
        for w in (self.t_cur, self.t_dur):
            w.setStyleSheet("font-size:11.5px; color:#8794A8;")
        trow.addWidget(self.t_cur)
        trow.addStretch(1)
        trow.addWidget(self.t_dur)
        left.addLayout(trow)

        holder = QWidget()
        holder.setLayout(left)
        holder.setFixedWidth(360)
        root.addWidget(holder)

        # ---------------- 右：歌词
        right = QVBoxLayout()
        right.setSpacing(8)
        head = QHBoxLayout()
        tip = QLabel("歌词")
        tip.setStyleSheet("font-size:12px; color:#7F8CA0; letter-spacing:2px;")
        head.addWidget(tip)
        head.addStretch(1)
        self.close_btn = QPushButton("×")
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.setFixedSize(32, 32)
        self.close_btn.setStyleSheet(
            "QPushButton{color:#C6D0E0; background:rgba(255,255,255,14);"
            "border:none; border-radius:8px; font-size:18px;}")
        head.addWidget(self.close_btn)
        right.addLayout(head)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.NoFrame)
        self.scroll.setStyleSheet("QScrollArea{background:transparent;}"
                                  "QScrollBar:vertical{width:0px;}")
        self.ly_box = QWidget()
        self.ly_box.setStyleSheet("background:transparent;")
        lay = QVBoxLayout(self.ly_box)
        lay.setContentsMargins(6, 120, 18, 140)
        lay.setSpacing(10)
        self.ly_labels = []
        self.ly_stretch = None
        self.scroll.setWidget(self.ly_box)
        right.addWidget(self.scroll, 1)
        root.addLayout(right, 1)

        self.timer = QTimer(self)
        self.timer.setInterval(120)
        self.timer.timeout.connect(self._tick)

        self.close_btn.clicked.connect(self.hide_me)
        self.play_btn.clicked.connect(self._toggle)
        self.prev_btn.clicked.connect(self._prev)
        self.next_btn.clicked.connect(self._next)
        self.mode_btn.clicked.connect(self._cycle_mode)
        self.slider.sliderPressed.connect(lambda: setattr(self, "_dragging", True))
        self.slider.sliderReleased.connect(self._seek)
        self.win.installEventFilter(self)
        self._apply_slider_qss()

    # ------------------------------------------------------------ 对外
    def open(self):
        self.setGeometry(self.win.rect())
        self.show()
        self.raise_()
        self.setFocus()
        self.refresh_song()
        self.timer.start()

    def hide_me(self):
        self.timer.stop()
        self.hide()

    def refresh_song(self):
        page = self.page
        pl = getattr(page, "player", None)
        song = None
        if 0 <= page.index < len(page.songs):
            song = page.songs[page.index]
        if song:
            self.title.setText(song.get("name") or "-")
            self.meta.setText(f"{song.get('singer') or '未知'} · {song.get('album') or '-'}")
            page.load_cover(song.get("albummid", ""), 300, self._set_cover)
        else:
            self.title.setText("未在播放")
            self.meta.setText("")
            self.cover.setPixmap(QPixmap())
        self.mode_btn.setText(page.mode_text())
        self._load_lyric(song)
        if pl is not None:
            self.t_dur.setText(_fmt(pl.duration()))

    def _set_cover(self, pm):
        if pm is None or pm.isNull():
            self.cover.setText("无封面")
            return
        self.cover.setText("")
        self.cover.setPixmap(_rounded(pm.scaled(300, 300, Qt.KeepAspectRatio,
                                               Qt.SmoothTransformation), 16))

    # ------------------------------------------------------------ 歌词
    def _load_lyric(self, song):
        for lb in self.ly_labels:
            lb.setParent(None)
            lb.deleteLater()
        self.ly_labels = []
        self.lyrics = []
        self._cur_line = -1
        if not song:
            self._put_text("暂无歌词")
            return
        mid = song.get("mid") or ""
        qq = self.page.qq
        from .workers import run_job

        job = run_job(lambda sig: qq.lyric(mid))
        job.signals.done.connect(self._on_lyric)
        job.signals.error.connect(lambda _e: self._put_text("歌词加载失败"))

    def _on_lyric(self, text):
        if not text or not text.strip():
            self._put_text("这首歌没有歌词")
            return
        self.lyrics = parse_lrc(text)
        if not self.lyrics:
            self._put_text(text.strip()[:400])
            return
        box = self.ly_box.layout()
        for ms, line in self.lyrics:
            lb = QLabel(line or " ")
            lb.setWordWrap(True)
            lb.setStyleSheet("font-size:16px; color:#7C8AA0;")
            box.addWidget(lb)
            self.ly_labels.append(lb)
        box.addStretch(1)

    def _put_text(self, text):
        box = self.ly_box.layout()
        lb = QLabel(text)
        lb.setWordWrap(True)
        lb.setStyleSheet("font-size:14px; color:#7C8AA0;")
        box.addWidget(lb)
        self.ly_labels.append(lb)
        box.addStretch(1)

    def _tick(self):
        pl = getattr(self.page, "player", None)
        if pl is None:
            return
        pos, dur = pl.position(), pl.duration()
        if not self._dragging and dur > 0:
            self.slider.setValue(int(min(1000, pos * 1000 / dur)))
        self.t_cur.setText(_fmt(pos))
        self.t_dur.setText(_fmt(dur))
        playing = QMediaPlayer is not None and pl.playbackState() == QMediaPlayer.PlayingState
        self.play_btn.setIcon(make_icon("pause" if playing else "play",
                                        "#FFFFFF", 22))
        self._sync_lyric(pos)

    def _sync_lyric(self, pos):
        if not self.lyrics:
            return
        idx = -1
        for i, (ms, _t) in enumerate(self.lyrics):
            if ms <= pos:
                idx = i
            else:
                break
        if idx == self._cur_line:
            return
        if 0 <= self._cur_line < len(self.ly_labels):
            self.ly_labels[self._cur_line].setStyleSheet(
                "font-size:16px; color:#7C8AA0;")
        self._cur_line = idx
        if 0 <= idx < len(self.ly_labels):
            lb = self.ly_labels[idx]
            lb.setStyleSheet(f"font-size:16px; font-weight:700; color:{PRIMARY};")
            self._scroll_to(lb)

    def _scroll_to(self, lb):
        """把当前歌词缓动滚到中间，别一下跳过去。"""
        bar = self.scroll.verticalScrollBar()
        vp = self.scroll.viewport().height()
        target = lb.y() + lb.height() // 2 - vp // 2
        target = max(bar.minimum(), min(bar.maximum(), target))
        if abs(target - bar.value()) <= 2:
            return
        if self._anim is not None:
            self._anim.stop()
        anim = QPropertyAnimation(bar, b"value", self)
        anim.setDuration(420)
        anim.setStartValue(bar.value())
        anim.setEndValue(target)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.start()
        self._anim = anim

    # ------------------------------------------------------------ 交互
    def _toggle(self):
        self.page.toggle_play()

    def _prev(self):
        self.page.prev_track()
        self.refresh_song()

    def _next(self):
        self.page.next_track(False)
        self.refresh_song()

    def _cycle_mode(self):
        self.page.cycle_mode()
        self.mode_btn.setText(self.page.mode_text())

    def _seek(self):
        self._dragging = False
        pl = getattr(self.page, "player", None)
        if pl is None:
            return
        dur = pl.duration()
        if dur > 0:
            pl.setPosition(int(self.slider.value() * dur / 1000))

    def _apply_slider_qss(self):
        self.slider.setStyleSheet(
            f"QSlider{{min-height:18px;max-height:18px;background:transparent;}}"
            f"QSlider::groove:horizontal{{height:4px;background:#2A3446;border-radius:2px;}}"
            f"QSlider::sub-page:horizontal{{background:{PRIMARY};border-radius:2px;}}"
            f"QSlider::handle:horizontal{{width:12px;height:12px;margin:-4px 0;"
            f"border-radius:6px;background:#FFFFFF;border:2px solid {PRIMARY};}}")

    def keyPressEvent(self, event):  # noqa: N802
        if event.key() == Qt.Key_Escape:
            self.hide_me()
            return
        if event.key() == Qt.Key_Space:
            self._toggle()
            return
        super().keyPressEvent(event)

    def eventFilter(self, obj, event):  # noqa: N802
        if obj is self.win and event.type() in (QEvent.Resize, QEvent.Move):
            if self.isVisible():
                self.setGeometry(self.win.rect())
        return super().eventFilter(obj, event)


def parse_lrc(text):
    """把 LRC 文本拆成 [(毫秒, 歌词)]，去掉元信息与空行。"""
    import re

    out = []
    tag = re.compile(r"\[(\d{1,3}):(\d{1,2})(?:[.:](\d{1,3}))?\]")
    meta = re.compile(r"^\[[a-zA-Z]+:")
    staff = re.compile(r"^(作词|作曲|编曲|词|曲|演唱|制作人|监制|出品|录音|混音|"
                       r"和声|吉他|贝斯|鼓|弦乐|统筹|企划|发行|OP|SP|母带|文案)\s*[：:]")
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line or meta.match(line):
            continue
        if staff.match(tag.sub("", line).strip()):
            continue
        stamps = list(tag.finditer(line))
        content = tag.sub("", line).strip()
        if not stamps:
            continue
        for m in stamps:
            mm = int(m.group(1))
            ss = int(m.group(2))
            frac = m.group(3) or "0"
            ms = int(frac.ljust(3, "0")[:3])
            out.append((mm * 60000 + ss * 1000 + ms, content))
    out.sort(key=lambda x: x[0])
    return out

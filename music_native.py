"""QQ 音乐（原生轻量版）：二维码登录 + 搜索 + vkey 直链播放。

不依赖内嵌浏览器，全部走 HTTP 接口，打包体积和普通启动器一致。
"""
import os
import random
import urllib.request
from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QScrollArea, QSizePolicy, QSlider,
                               QVBoxLayout, QWidget)

from core.config import DATA_DIR, cfg
from core.plat import open_path

from . import theme as _theme
from .theme import (Badge, Card, PRIMARY, PRIMARY_DARK, icon_button, label,
                    make_icon)
from .workers import run_job

try:
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

    HAS_MULTIMEDIA = True
except Exception:
    HAS_MULTIMEDIA = False


def _round_pixmap(pm: QPixmap, radius: int) -> QPixmap:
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


def heart_icon(color, size=14, filled=True):
    """自绘心形图标，避免 ♥ / ♡ 在个别字体里变豆腐块。"""
    pm = QPixmap(size * 3, size * 3)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(pm.width() / 16.0, pm.height() / 16.0)
    path = QPainterPath()
    path.moveTo(8.0, 14.4)
    path.cubicTo(-1.6, 8.2, 1.4, 1.2, 8.0, 4.9)
    path.cubicTo(14.6, 1.2, 17.6, 8.2, 8.0, 14.4)
    if filled:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color))
    else:
        p.setPen(QPen(QColor(color), 1.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
    p.drawPath(path)
    p.end()
    pm.setDevicePixelRatio(3)
    return QIcon(pm)


def _fmt(ms) -> str:
    try:
        s = int(ms) // 1000
    except Exception:
        s = 0
    return f"{s // 60}:{s % 60:02d}"


class ClickLabel(QLabel):
    """点一下就能触发（用来点歌名开沉浸式播放）。"""

    clicked = Signal()

    def mouseReleaseEvent(self, event):  # noqa: N802
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class Row(QWidget):
    """一条搜索结果。"""

    def __init__(self, page, idx, song):
        super().__init__()
        self.page = page
        self.idx = idx
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(10)

        self.cover = QLabel(str(idx + 1))
        self.cover.setFixedSize(46, 46)
        self.cover.setAlignment(Qt.AlignCenter)
        self.cover.setStyleSheet(
            "background:#F1F3F7; border-radius:8px; color:#A9B2BF; font-size:11px;")
        lay.addWidget(self.cover)
        self.page.load_cover(song.get("albummid", ""), 46, self._set_cover)

        box = QVBoxLayout()
        box.setSpacing(1)
        title_row = QHBoxLayout()
        title_row.setSpacing(6)
        name = QLabel(song["name"] or "-")
        name.setStyleSheet("font-size:13px; font-weight:600;")
        title_row.addWidget(name)
        if song.get("vip"):
            b = Badge("VIP", "pink")
            title_row.addWidget(b)
        title_row.addStretch(1)
        box.addLayout(title_row)
        meta = QLabel(f"{song['singer'] or '未知'} · {song['album'] or '-'}")
        meta.setStyleSheet("color:#8B95A3; font-size:11px;")
        box.addWidget(meta)
        lay.addLayout(box, 1)

        dur = QLabel(_fmt((song.get("seconds") or 0) * 1000))
        dur.setStyleSheet("color:#98A2B3; font-size:11.5px;")
        lay.addWidget(dur)

        self.song = song
        self.heart = None
        if getattr(page, "local_like", False):
            self.heart = QPushButton("")
            self.heart.setObjectName("Heart")
            self.heart.setFixedSize(26, 26)
            self.heart.setFlat(True)
            self.heart.setCursor(Qt.PointingHandCursor)
            self.heart.setIconSize(QSize(15, 15))
            self.heart.setStyleSheet(
                "QPushButton{border:none; background:rgba(255,255,255,0.0);"
                " border-radius:13px;} QPushButton:hover{background:rgba(255,255,255,0.75);}")
            self._sync_heart()
            self.heart.clicked.connect(lambda _=False, s=song: self.page.toggle_like_song(s))
            lay.addWidget(self.heart)

        play = icon_button("play", PRIMARY_DARK, 14, "  播放", "Soft")
        play.clicked.connect(lambda _=False, i=idx: self.page.play_index(i))
        lay.addWidget(play)

    def _sync_heart(self):
        if self.heart is None:
            return
        liked = self.page.is_liked(self.song)
        self.heart.setIcon(heart_icon(PRIMARY if liked else "#C0C7D2", 14, liked))
        self.heart.setToolTip("取消收藏" if liked else "收藏到「我喜欢」")

    def _set_cover(self, pm):

        if pm is None or pm.isNull():
            return
        self.cover.setText("")
        self.cover.setPixmap(_round_pixmap(
            pm.scaled(46, 46, Qt.KeepAspectRatio, Qt.SmoothTransformation), 8))

    def enterEvent(self, event):  # noqa: N802
        self.setStyleSheet("background:#FAFBFC; border-radius:8px;")
        super().enterEvent(event)

    def leaveEvent(self, event):  # noqa: N802
        self.setStyleSheet("")
        super().leaveEvent(event)


class NativeQQPage(QWidget):
    local_like = True      # 心形收藏（本地「我喜欢」）

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setObjectName("MusicPage")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(self._bg_qss())
        self.songs = []
        self.index = -1
        self._current_url = ""
        self._local_fallback = False
        self._cover_cache = {}
        self._loading_recommend = False
        self.mode = "loop"
        self.immersive = None
        self._dur = 0

        from core.qqmusic import QQMusic

        self.qq = QQMusic()

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        # ---------------- 顶栏
        bar = Card()
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(16, 10, 12, 10)
        bl.setSpacing(8)
        bl.addWidget(label("QQ 音乐", "H2"))
        self.state_badge = Badge("未登录", "gray")
        bl.addWidget(self.state_badge)

        self.search = QLineEdit()
        self.search.setPlaceholderText("搜歌名 / 歌手 / 专辑，回车搜索")
        self.search.setMinimumWidth(220)
        self.search.returnPressed.connect(self.do_search)
        bl.addWidget(self.search, 1)

        reco_btn = QPushButton("推荐")
        reco_btn.setObjectName("Ghost")
        reco_btn.setCursor(Qt.PointingHandCursor)
        reco_btn.setToolTip("回到热歌榜推荐")
        reco_btn.clicked.connect(self.load_recommend)
        bl.addWidget(reco_btn)

        search_btn = QPushButton("搜索")
        search_btn.setObjectName("Primary")
        search_btn.setCursor(Qt.PointingHandCursor)
        search_btn.clicked.connect(self.do_search)
        bl.addWidget(search_btn)

        self.login_btn = QPushButton("  扫码登录")
        self.login_btn.setObjectName("Ghost")
        self.login_btn.setIcon(make_icon("user", PRIMARY_DARK, 15))
        self.login_btn.setCursor(Qt.PointingHandCursor)
        self.login_btn.clicked.connect(self.open_login)
        bl.addWidget(self.login_btn)

        self.wx_btn = QPushButton("  微信登录")
        self.wx_btn.setObjectName("Ghost")
        self.wx_btn.setIcon(make_icon("user", PRIMARY_DARK, 15))
        self.wx_btn.setCursor(Qt.PointingHandCursor)
        self.wx_btn.clicked.connect(self.open_wx_login)
        bl.addWidget(self.wx_btn)

        self.like_btn = QPushButton("  我喜欢")
        self.like_btn.setObjectName("Ghost")
        self.like_btn.setCursor(Qt.PointingHandCursor)
        self.like_btn.setToolTip("本地「我喜欢」歌单：在列表里点 ♡ 收藏")
        self.like_btn.clicked.connect(self.load_like)
        bl.addWidget(self.like_btn)

        self.logout_btn = QPushButton("退出登录")
        self.logout_btn.setObjectName("Ghost")
        self.logout_btn.setCursor(Qt.PointingHandCursor)
        self.logout_btn.clicked.connect(self.logout)
        bl.addWidget(self.logout_btn)

        web = icon_button("globe", PRIMARY_DARK, 15, "  网页版", "Ghost")
        web.clicked.connect(self.open_browser)
        bl.addWidget(web)
        lay.addWidget(bar)

        # ---------------- 列表（卡片包一层，浅色页面里不悬空）
        list_card = Card()
        cl = QVBoxLayout(list_card)
        cl.setContentsMargins(10, 8, 10, 6)
        cl.setSpacing(4)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        self.list_box = QVBoxLayout(inner)
        self.list_box.setContentsMargins(4, 4, 8, 4)
        self.list_box.setSpacing(2)
        scroll.setWidget(inner)
        cl.addWidget(scroll, 1)

        self.hint = label("搜索一首歌开始。游客可以直接听免费歌曲；"
                          "会员歌曲需要扫码登录有会员的账号。", "MutedSm", wrap=True)
        self.hint.setContentsMargins(6, 0, 6, 2)
        cl.addWidget(self.hint)
        lay.addWidget(list_card, 1)

        # ---------------- 底部播放条
        player_bar = Card()
        pl = QHBoxLayout(player_bar)
        pl.setContentsMargins(14, 10, 14, 10)
        pl.setSpacing(10)

        self.play_btn = icon_button("play", PRIMARY_DARK, 16, "", "Soft", "播放 / 暂停")
        self.play_btn.setFixedSize(34, 34)
        self.play_btn.clicked.connect(self.toggle_play)
        pl.addWidget(self.play_btn)

        info = QVBoxLayout()
        info.setSpacing(1)
        self.now_title = ClickLabel("未在播放")
        self.now_title.setCursor(Qt.PointingHandCursor)
        self.now_title.setToolTip("点歌名进入沉浸式播放")
        self.now_title.clicked.connect(self.open_immersive)
        self.now_title.setStyleSheet("font-size:12.5px; font-weight:600;")
        self.now_title.setMaximumWidth(280)
        self.now_meta = QLabel("选中列表里的歌曲即可播放")
        self.now_meta.setStyleSheet("color:#98A2B3; font-size:10.5px;")
        self.now_meta.setMaximumWidth(280)
        info.addWidget(self.now_title)
        info.addWidget(self.now_meta)
        pl.addLayout(info)

        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, 1000)
        self.slider.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.slider.setStyleSheet(self._slider_qss())
        self.slider.sliderReleased.connect(self._seek)
        pl.addWidget(self.slider, 1)

        self.time_label = QLabel("0:00 / 0:00")
        self.time_label.setStyleSheet("color:#98A2B3; font-size:11px;")
        pl.addWidget(self.time_label)

        self.mode_btn = QPushButton("列表循环")
        self.mode_btn.setObjectName("Ghost")
        self.mode_btn.setCursor(Qt.PointingHandCursor)
        self.mode_btn.setToolTip("点击切换：列表循环 / 单曲循环 / 随机播放")
        self.mode_btn.clicked.connect(self.cycle_mode)
        pl.addWidget(self.mode_btn)

        prev = icon_button("prev", PRIMARY_DARK, 14, "", "Soft", "上一首")
        prev.clicked.connect(self.prev_track)
        pl.addWidget(prev)
        nxt = icon_button("next", PRIMARY_DARK, 14, "", "Soft", "下一首")
        nxt.clicked.connect(lambda: self.next_track(False))
        pl.addWidget(nxt)
        lay.addWidget(player_bar)

        self.player = None
        self.audio = None
        if HAS_MULTIMEDIA:
            self.player = QMediaPlayer(self)
            self.audio = QAudioOutput(self)
            self.player.setAudioOutput(self.audio)
            self.player.positionChanged.connect(self._on_pos)
            self.player.durationChanged.connect(self._on_dur)
            self.player.playbackStateChanged.connect(lambda *_a: self._sync_button())
            self.player.mediaStatusChanged.connect(self._on_status)
            self.player.errorOccurred.connect(self._on_error)
            self._volume()
        else:
            self.play_btn.setEnabled(False)
            self.now_meta.setText("这个打包里没有多媒体组件")

        self.refresh()

    # ---------------- 登录
    def refresh(self):
        try:
            self.update_like_button()
        except Exception:
            pass
        if not self.songs and not self._loading_recommend:
            self.load_recommend()
        logged = self.qq.logged_in
        self.state_badge.setText(self.qq.display_name() if logged else "未登录")
        self.state_badge.set_kind("green" if logged else "gray")
        self.login_btn.setVisible(not logged)
        self.wx_btn.setVisible(not logged)
        self.logout_btn.setVisible(logged)

    def open_login(self):
        self._open_qr("qq")

    def open_wx_login(self):
        self._open_qr("wx")

    def _open_qr(self, mode):
        from .qqmusic_dialog import QRLoginDialog

        dlg = QRLoginDialog(self.win, self.qq, mode)
        if dlg.exec():
            self.refresh()
            self.win.show_toast("QQ 音乐已登录", self.qq.display_name(), seconds=4)
            if not self.songs:
                self.search.setText("")
        else:
            self.refresh()

    def logout(self):
        self.qq.logout()
        self.refresh()
        self.win.show_toast("已退出 QQ 音乐", "登录信息已清除", seconds=4)

    def open_browser(self):
        try:
            open_path("https://y.qq.com/")
        except Exception:
            pass

    # ---------------- 我喜欢（本地收藏，QQ 音乐没有可用的云歌单接口）
    def _likes_path(self):
        return Path(DATA_DIR) / "qq_likes.json"

    def like_store(self):
        if getattr(self, "_likes_loaded", False):
            return self._likes
        self._likes = []
        try:
            import json
            raw = json.loads(self._likes_path().read_text("utf-8"))
            if isinstance(raw, list):
                self._likes = [r for r in raw if isinstance(r, dict) and r.get("mid")]
        except Exception:
            self._likes = []
        self._likes_loaded = True
        return self._likes

    def _save_likes(self):
        try:
            import json
            p = self._likes_path()
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(self._likes, ensure_ascii=False, indent=1), "utf-8")
        except Exception:
            pass

    def is_liked(self, song):
        mid = (song or {}).get("mid") or ""
        if not mid:
            return False
        return any(r.get("mid") == mid for r in self.like_store())

    def toggle_like_song(self, song):
        mid = (song or {}).get("mid") or ""
        if not mid:
            return
        store = self.like_store()
        for i, r in enumerate(store):
            if r.get("mid") == mid:
                store.pop(i)
                self._save_likes()
                self._refresh_hearts()
                self.win.show_toast("已取消喜欢", song.get("name", ""), seconds=2)
                return
        store.append({k: song.get(k) for k in
                      ("mid", "name", "singer", "album", "albummid", "vip", "seconds")})
        self._save_likes()
        self._refresh_hearts()
        self.win.show_toast("已加入我喜欢", song.get("name", ""), seconds=2)

    def update_like_button(self):
        try:
            self.like_btn.setText("  我喜欢 %d" % len(self.like_store()))
        except Exception:
            pass

    def _refresh_hearts(self):
        self.update_like_button()
        for i in range(self.list_box.count()):
            w = self.list_box.itemAt(i).widget()
            if isinstance(w, Row):
                w._sync_heart()

    def load_like(self):
        rows = self.like_store()
        if not rows:
            self._fill([], "")
            self.hint.setText("「我喜欢」还没有歌：在列表里点 ♡ 收藏")
            return
        self._fill(rows, "")
        self.hint.setText("我喜欢 · 共 %d 首（本地收藏）" % len(rows))

    # ---------------- 搜索
    def do_search(self):
        keyword = self.search.text().strip()
        if not keyword:
            return
        self.hint.setText(f"正在搜索「{keyword}」…")
        qq = self.qq

        job = run_job(lambda sig: qq.search(keyword, 30))
        job.signals.done.connect(lambda rows: self._fill(rows, keyword))
        job.signals.error.connect(lambda e: self.hint.setText(f"搜索失败：{e}"))

    def load_recommend(self):
        """进音乐页时先给一屏推荐（热歌榜）。"""
        if self._loading_recommend:
            return
        self._loading_recommend = True
        self.hint.setText("正在加载推荐…")
        qq = self.qq
        job = run_job(lambda sig: qq.recommend(30))
        job.signals.done.connect(self._on_recommend)
        job.signals.error.connect(self._on_recommend)

    def _on_recommend(self, rows=None):
        self._loading_recommend = False
        if not rows:
            self.hint.setText("推荐没加载出来，直接搜歌吧")
            return
        self._fill(rows, None)

    def _fill(self, rows, keyword):
        self.songs = rows or []
        while self.list_box.count():
            item = self.list_box.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        for i, song in enumerate(self.songs):
            self.list_box.addWidget(Row(self, i, song))
        self.list_box.addStretch(1)
        if self.songs:
            if keyword:
                self.hint.setText(f"「{keyword}」共 {len(self.songs)} 条结果，点「播放」开始听")
            else:
                self.hint.setText(f"推荐 · 热歌榜 {len(self.songs)} 首，点「播放」开始听")
        else:
            self.hint.setText("没搜到结果，换个关键词试试")

    # ---------------- 播放
    # ---------------- 封面
    def load_cover(self, albummid, size, cb):
        if not albummid:
            cb(None)
            return
        size = 68 if size <= 70 else (150 if size <= 200 else 300)
        key = (albummid, size)
        pm = self._cover_cache.get(key)
        if pm is not None:
            cb(pm)
            return
        path = Path(DATA_DIR) / "qqmusic_covers" / f"{albummid}_{size}.jpg"
        if path.exists():
            pm = QPixmap(str(path))
            if not pm.isNull():
                self._cover_cache[key] = pm
                cb(pm)
                return
        url = (f"https://y.gtimg.cn/music/photo_new/T002R{size}x{size}M000"
               f"{albummid}.jpg")

        def _cb(data):
            pm = QPixmap()
            if data and pm.loadFromData(data):
                self._cover_cache[key] = pm
                cb(pm)

        job = run_job(lambda sig: self._fetch_cover(url, path))
        job.signals.done.connect(_cb)

    def _fetch_cover(self, url, path):
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as r:
                data = r.read()
            if data:
                path.write_bytes(data)
            return data
        except Exception:
            return b""

    # ---------------- 沉浸式播放
    def open_immersive(self):
        if not self.songs:
            self.win.show_toast("还没选歌", "先搜一首并点播放，再进沉浸式", seconds=3)
            return
        if self.immersive is None:
            from .immersive import ImmersivePlayer

            self.immersive = ImmersivePlayer(self.win, self)
        self.immersive.open()

    # ---------------- 播放模式
    def mode_text(self):
        return {"loop": "列表循环", "single": "单曲循环",
                "shuffle": "随机播放"}.get(self.mode, "列表循环")

    def cycle_mode(self):
        order = ("loop", "single", "shuffle")
        self.mode = order[(order.index(self.mode) + 1) % len(order)]
        self.mode_btn.setText(self.mode_text())
        self.win.show_toast("播放模式", self.mode_text(), seconds=2)

    def play_index(self, idx):
        if not (0 <= idx < len(self.songs)):
            return
        self.index = idx
        song = self.songs[idx]
        self.now_title.setText(song["name"])
        self.now_meta.setText(f"{song['singer']} · 正在获取播放地址…")
        if self.immersive is not None and self.immersive.isVisible():
            self.immersive.refresh_song()
        self._local_fallback = False
        qq = self.qq
        mid = song["mid"]
        job = run_job(lambda sig: qq.song_url(mid))
        job.signals.done.connect(lambda url, s=song: self._start_url(url, s))
        job.signals.error.connect(lambda e: self.now_meta.setText(f"取地址失败：{e}"))

    def _start_url(self, url, song):
        if not url:
            self.now_meta.setText("没有播放地址（会员歌曲需要登录会员账号）")
            self.win.show_toast("无法播放", "这首歌需要会员权限，或版权方下架了", seconds=5)
            return
        if self.player is None:
            return
        try:
            self.win.music.on_online_start(self)
        except Exception:
            pass
        self._current_url = url
        self.now_meta.setText(f"{song['singer']} · 加载中…")
        try:
            self.player.setSource(QUrl(url))
            self.player.play()
        except Exception as e:
            self.now_meta.setText(str(e))

    def _on_error(self, *_a):
        # 直链播不了就下载到本地再播一次
        if self._local_fallback or not self._current_url or self.player is None:
            if self.player is not None:
                self.now_meta.setText("播放出错，换一首试试")
            return
        self._local_fallback = True
        url = self._current_url
        self.now_meta.setText("直链播放失败，正在下载…")
        job = run_job(lambda sig: self._download(url))
        job.signals.done.connect(self._play_local)
        job.signals.error.connect(lambda e: self.now_meta.setText(f"下载失败：{e}"))

    def _download(self, url) -> str:
        cache = Path(DATA_DIR) / "qqmusic_cache"
        cache.mkdir(parents=True, exist_ok=True)
        name = Path(url.split("?")[0]).name or "song.mp3"
        dest = cache / name
        if dest.exists() and dest.stat().st_size > 0:
            return str(dest)
        tmp = dest.with_suffix(".part")
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r, open(tmp, "wb") as f:
            while True:
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                f.write(chunk)
        os.replace(tmp, dest)
        return str(dest)

    def _play_local(self, path):
        if not path or self.player is None:
            return
        self.now_meta.setText(self.now_meta.text().replace("正在下载…", "本地缓存播放"))
        self.player.setSource(QUrl.fromLocalFile(path))
        self.player.play()

    def toggle_play(self):
        if self.player is None:
            return
        if self.player.playbackState() == QMediaPlayer.PlayingState:
            self._user_paused = True
            self.player.pause()
        else:
            self._user_paused = False
            self.player.play()

    def _auto_advance(self):
        if not self.songs:
            return
        if self.mode == "single":
            self.play_index(self.index if self.index >= 0 else 0)
            return
        if self.mode == "shuffle" and len(self.songs) > 1:
            idx = self.index
            while idx == self.index:
                idx = random.randrange(len(self.songs))
            self.play_index(idx)
            return
        self.next_track(auto=True)

    def prev_track(self):
        if not self.songs:
            return
        self.play_index((self.index - 1) % len(self.songs))

    def next_track(self, auto=False):
        if not self.songs:
            return
        if self.mode == "shuffle" and len(self.songs) > 1:
            idx = self.index
            while idx == self.index:
                idx = random.randrange(len(self.songs))
            self.play_index(idx)
            return
        self.play_index((self.index + 1) % len(self.songs))

    def _on_status(self, status):
        if status == QMediaPlayer.EndOfMedia:
            self._auto_advance()
            return
        if status in (QMediaPlayer.LoadedMedia, QMediaPlayer.BufferedMedia):
            cur = self.songs[self.index] if 0 <= self.index < len(self.songs) else None
            if cur:
                tag = "本地缓存" if self._local_fallback else ""
                parts = [cur.get("singer") or "", cur.get("album") or "", tag]
                self.now_meta.setText(" · ".join([p for p in parts if p]))

    def _on_dur(self, dur):
        self._dur = dur
        self.time_label.setText(f"{_fmt(self.player.position())} / {_fmt(dur)}")

    def _on_pos(self, pos):
        if not self.slider.isSliderDown() and self._dur > 0:
            self.slider.setValue(int(pos * 1000 / self._dur))
        self.time_label.setText(f"{_fmt(pos)} / {_fmt(self._dur)}")

    def _seek(self):
        if self.player is None or self._dur <= 0:
            return
        self.player.setPosition(int(self.slider.value() * self._dur / 1000))

    def _sync_button(self):
        playing = (self.player is not None
                   and self.player.playbackState() == QMediaPlayer.PlayingState)
        self.play_btn.setIcon(make_icon("pause" if playing else "play", PRIMARY_DARK, 16))
        # 兜底：没经过用户操作却自己变成暂停（个别机器上音频设备切换会这样），
        # 半秒后自动续播，避免"播三秒就停"。
        if (not playing and self.player is not None
                and not getattr(self, "_user_paused", False)
                and self.player.playbackState() == QMediaPlayer.PausedState):
            pos = self.player.position()
            dur = self.player.duration()
            if pos > 0 and (dur <= 0 or pos < dur - 1500):
                from PySide6.QtCore import QTimer as _QT

                _QT.singleShot(400, self._auto_resume)

    def _auto_resume(self):
        if self.player is None or getattr(self, "_user_paused", False):
            return
        if self.player.playbackState() == QMediaPlayer.PausedState:
            self.player.play()

    def _bg_qss(self):
        return (f"#MusicPage{{background:{_theme.PAGE_BG};"
                f"border-radius:16px;}}")

    def _slider_qss(self):
        return (f"QSlider{{min-height:16px;max-height:16px;background:transparent;}}"
                f"QSlider::groove:horizontal{{height:4px;background:#EAEDF2;border-radius:2px;}}"
                f"QSlider::sub-page:horizontal{{background:{PRIMARY};border-radius:2px;}}"
                f"QSlider::handle:horizontal{{width:12px;height:12px;margin:-4px 0;"
                f"border-radius:6px;background:#FFFFFF;border:2px solid {PRIMARY};}}")

    def _volume(self):
        if self.audio is None:
            return
        try:
            self.audio.setVolume(max(0.0, min(1.0, float(cfg.get("music_volume", 70)) / 100.0)))
        except Exception:
            self.audio.setVolume(0.7)

    def retheme(self):
        self.update()
        self.play_btn.setIcon(make_icon("play", PRIMARY_DARK, 16))
        self.setStyleSheet(self._bg_qss())
        if hasattr(self, "slider"):
            self.slider.setStyleSheet(self._slider_qss())
        for w in self.findChildren(Card):
            w.update()

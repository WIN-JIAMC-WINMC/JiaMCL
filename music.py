"""本地音乐：右下角一个圆形浮标。

左键：暂停 / 继续    右键：下一首    按住可以拖到别处
只在设置里打开「播放本地音乐」之后才出现，不占用主界面布局。
"""
import os
from pathlib import Path

from PySide6.QtCore import QRectF, Qt, QUrl
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from . import theme as _theme

AUDIO_EXTS = (".mp3", ".flac", ".wav", ".ogg", ".m4a", ".aac", ".wma")

try:
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

    HAS_MULTIMEDIA = True
except Exception:  # 打包时被裁掉 / 系统缺多媒体组件
    HAS_MULTIMEDIA = False


ROOT_DIR_NAME = "JiaMC音乐"


def default_music_dir() -> str:
    """默认目录：C 盘根目录下的「JiaMC音乐」，建不了就退回系统音乐文件夹。"""
    drive = (os.environ.get("SystemDrive") or "C:").rstrip("\\") + "\\"
    p = Path(drive) / ROOT_DIR_NAME
    try:
        p.mkdir(parents=True, exist_ok=True)
        probe = p / ".jiamc_write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return str(p)
    except Exception:
        pass
    home = Path.home()
    for name in ("Music", "音乐"):
        q = home / name
        if q.is_dir():
            return str(q)
    return str(home / "Music")


def ensure_music_dir() -> str:
    """第一次启动就把默认目录建出来，并把路径写回配置（用户自己改过的目录优先）。"""
    try:
        from core.config import cfg
    except Exception:
        return default_music_dir()

    cur = str(cfg.get("music_dir") or "").strip()
    if cur:
        try:
            Path(cur).mkdir(parents=True, exist_ok=True)
            return cur
        except Exception:
            pass

    path = default_music_dir()
    try:
        Path(path).mkdir(parents=True, exist_ok=True)
    except Exception:
        pass
    try:
        cfg["music_dir"] = path
        cfg.save()
    except Exception:
        pass
    return path


def _dim(color, alpha):
    c = QColor(color)
    c.setAlpha(alpha)
    return c


def scan_tracks(folder: str):
    """递归扫目录里的音频文件，按路径排序，保证每次顺序一致。"""
    root = Path(folder or default_music_dir())
    if not root.is_dir():
        return []
    out = []
    for dirpath, _dirs, files in os.walk(root):
        for name in files:
            if name.lower().endswith(AUDIO_EXTS):
                out.append(str(Path(dirpath) / name))
    out.sort()
    return out


class MusicDot(QWidget):
    SIZE = 58

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.online_page = None
        self.online_pages = []
        self.active_page = None
        self.setFixedSize(self.SIZE, self.SIZE)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setToolTip("本地音乐")

        self.tracks = []
        self.index = -1
        self._press = None
        self._moved = False
        self._pos = 0
        self._dur = 0
        self.player = None
        self.audio = None

        if HAS_MULTIMEDIA:
            self.player = QMediaPlayer(self)
            self.audio = QAudioOutput(self)
            self.player.setAudioOutput(self.audio)
            self.player.mediaStatusChanged.connect(self._on_status)
            self.player.positionChanged.connect(self._on_pos)
            self.player.durationChanged.connect(self._on_dur)
            self.player.errorOccurred.connect(lambda *_a: self._fail_next())

    # ------------------------------------------------------------ 在线音乐接入
    def attach_online(self, page):
        """把在线音乐页接进来（QQ / 网易云各接一次）：共用进度环、左键暂停、右键下一首。"""
        if page is None or page in self.online_pages:
            return
        pl = getattr(page, "player", None)
        if pl is None:
            return
        self.online_pages.append(page)
        if self.active_page is None:
            self.active_page = page
            self.online_page = page
        pl.positionChanged.connect(self._on_pos)
        pl.durationChanged.connect(self._on_dur)
        pl.playbackStateChanged.connect(lambda *_a: self.update())

    def _live_page(self):
        """当前在放的在线页：优先最后一次点播的那一页。"""
        order = ([self.active_page] if self.active_page is not None else []) + self.online_pages
        for pg in order:
            pl = getattr(pg, "player", None) if pg is not None else None
            if pl is None:
                continue
            try:
                if (not pl.source().isEmpty()
                        and pl.playbackState() != QMediaPlayer.StoppedState):
                    return pg
            except Exception:
                continue
        return self.active_page

    def _online_player(self):
        pg = self._live_page()
        pl = getattr(pg, "player", None) if pg is not None else None
        if pl is None:
            return None
        try:
            if pl.source().isEmpty():
                return None
            if pl.playbackState() == QMediaPlayer.StoppedState:
                return None
        except Exception:
            return None
        return pl

    def on_online_start(self, page=None):
        """在线歌开始播：本地音乐让位，浮标同步显示这一页的进度与播放状态。"""
        if page is not None and page in self.online_pages:
            self.active_page = page
            self.online_page = page
        if self.player is not None:
            try:
                self.player.stop()
            except Exception:
                pass
        self._pos = self._dur = 0
        pg = self._live_page()
        name, src = "", ""
        try:
            idx = pg.index
            if 0 <= idx < len(pg.songs):
                s = pg.songs[idx]
                name = "%s - %s" % (s.get("name", ""), s.get("singer", ""))
            src = "网易云音乐" if "Netease" in type(pg).__name__ else "QQ 音乐"
        except Exception:
            name, src = "", ""
        self.setToolTip("%s　%s\n左键 暂停 / 继续　右键 下一首" % (src, name))
        self.show()
        self.raise_()
        self.update()

    # ------------------------------------------------------------ 播放控制
    def start(self, folder: str = ""):
        if not HAS_MULTIMEDIA:
            self.win.show_toast("音乐功能不可用", "这个版本的打包里缺多媒体组件", seconds=5)
            return False
        self.tracks = scan_tracks(folder)
        if not self.tracks:
            self.win.show_toast("没找到音乐", "目录里没有 mp3 / flac / wav", seconds=5)
            return False
        self._volume()
        self.index = 0
        self._load_and_play()
        self.show()
        self.raise_()
        return True

    def reload(self, folder: str = ""):
        cur = self.current_path()
        self.tracks = scan_tracks(folder)
        if not self.tracks:
            self.stop()
            return
        self.index = self.tracks.index(cur) if cur in self.tracks else 0
        self._load_and_play()

    def stop(self):
        if self.player is not None:
            self.player.stop()
        self.tracks = []
        self.index = -1
        self._pos = self._dur = 0
        self.hide()

    def current_path(self):
        if 0 <= self.index < len(self.tracks):
            return self.tracks[self.index]
        return ""

    def toggle(self):
        page = self._live_page()
        online = self._online_player()
        if online is not None and page is not None:
            page.toggle_play()
            self.update()
            return
        if self.player is None or not self.tracks:
            return
        if self.player.playbackState() == QMediaPlayer.PlayingState:
            self.player.pause()
        else:
            if self.player.source().isEmpty():
                self._load_and_play()
            else:
                self.player.play()
        self.update()

    def next_track(self, auto=False):
        page = self._live_page()
        if page is not None and (auto or self._online_player() is not None):
            page.next_track(False)
            self.update()
            return
        if not self.tracks:
            return
        self.index = (self.index + 1) % len(self.tracks)
        self._load_and_play()
        if not auto:
            self.win.show_toast("下一首", Path(self.current_path()).stem, seconds=2)

    def _load_and_play(self):
        path = self.current_path()
        if not path or self.player is None:
            return
        page = self.online_page
        if page is not None and getattr(page, "player", None) is not None:
            try:
                page.player.stop()
            except Exception:
                pass
        self.player.setSource(QUrl.fromLocalFile(path))
        if self.audio is not None:
            self.audio.setMuted(False)
        self.player.play()
        self._volume()
        self.setToolTip(f"{Path(path).stem}\n左键 暂停 / 继续　右键 下一首")
        self.update()

    def _volume(self):
        if self.audio is None:
            return
        try:
            from core.config import cfg

            self.audio.setVolume(max(0.0, min(1.0, float(cfg.get("music_volume", 70)) / 100.0)))
        except Exception:
            self.audio.setVolume(0.7)

    def _on_status(self, status):
        if status == QMediaPlayer.EndOfMedia:
            self.next_track(auto=True)
        self.update()

    def _on_pos(self, pos):
        self._pos = pos
        self.update()

    def _on_dur(self, dur):
        self._dur = dur
        self.update()

    def _fail_next(self):
        # 文件坏了就往下跳，最多跳过整张列表
        if len(self.tracks) > 1:
            self.next_track(auto=True)

    # ------------------------------------------------------------ 交互
    def mousePressEvent(self, event):  # noqa: N802
        self._press = event.globalPosition().toPoint()
        self._moved = False

    def mouseMoveEvent(self, event):  # noqa: N802
        if self._press is None or not (event.buttons() & Qt.LeftButton):
            return
        delta = event.globalPosition().toPoint() - self._press
        if delta.manhattanLength() > 4:
            self._moved = True
            self.move(self.pos() + delta)
            self._press = event.globalPosition().toPoint()

    def mouseReleaseEvent(self, event):  # noqa: N802
        was_click = not self._moved
        self._press = None
        if not was_click:
            self._keep_inside()
            return
        if event.button() == Qt.LeftButton:
            self.toggle()
        elif event.button() == Qt.RightButton:
            self.next_track()

    def _keep_inside(self):
        parent = self.parentWidget()
        if parent is None:
            return
        x = max(0, min(self.x(), parent.width() - self.width()))
        y = max(0, min(self.y(), parent.height() - self.height()))
        self.move(x, y)

    # ------------------------------------------------------------ 绘制
    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        base = QColor(_theme.PRIMARY)
        r = QRectF(3, 3, self.width() - 6, self.height() - 6)

        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 235))
        p.drawEllipse(r)

        # 进度环
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(_dim(base, 40), 3))
        p.drawEllipse(r)
        online = self._online_player()
        pos, dur = self._pos, self._dur
        active = online or self.player
        if online is not None:
            try:
                pos, dur = online.position(), online.duration()
            except Exception:
                pos, dur = self._pos, self._dur
        if dur > 0:
            p.setPen(QPen(_dim(base, 215), 3, Qt.SolidLine, Qt.RoundCap))
            span = int(-360 * 16 * min(1.0, pos / dur))
            p.drawArc(r, 90 * 16, span)

        playing = (active is not None
                   and active.playbackState() == QMediaPlayer.PlayingState)
        p.setPen(Qt.NoPen)
        p.setBrush(base)
        cx, cy = self.width() / 2, self.height() / 2
        if playing:
            p.drawRoundedRect(QRectF(cx - 6, cy - 9, 4.5, 18), 2, 2)
            p.drawRoundedRect(QRectF(cx + 1.5, cy - 9, 4.5, 18), 2, 2)
        else:
            from PySide6.QtGui import QPolygonF
            from PySide6.QtCore import QPointF

            tri = QPolygonF([QPointF(cx - 5, cy - 9), QPointF(cx + 9, cy), QPointF(cx - 5, cy + 9)])
            p.drawPolygon(tri)
        p.end()

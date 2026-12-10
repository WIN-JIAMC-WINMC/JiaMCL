"""网易云音乐页：完整复用 QQ 音乐页的界面（列表/封面/播放条/全屏歌词/播放模式/音量），
后端换成网易云接口。额外提供「我喜欢」歌单（与手机同步）和网易云登录弹窗。
"""
import hashlib
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLabel, QPushButton

from core.config import DATA_DIR

from .music_native import NativeQQPage
from .workers import run_job


class NeteasePage(NativeQQPage):
    local_like = False     # 网易云的心形在手机端，这里不显示收藏按钮

    def __init__(self, win):
        super().__init__(win)
        from core.netease_music import NeteaseMusic

        self.qq = NeteaseMusic()

        # 标题与登录按钮改成网易云
        for lb in self.findChildren(QLabel):
            if lb.text() == "QQ 音乐":
                lb.setText("网易云音乐")
        self.wx_btn.hide()

        bar = self.login_btn.parentWidget()
        bl = bar.layout() if bar is not None else None
        self.like_btn.setToolTip("同步手机网易云的「我喜欢的音乐」")
        self.login_btn.setText("  网易云登录")

        # 全屏歌词按钮（父类靠点歌名进沉浸式，这里给一个显式入口）
        self.immersive_btn = QPushButton("  全屏歌词")
        self.immersive_btn.setObjectName("Ghost")
        self.immersive_btn.setCursor(Qt.PointingHandCursor)
        self.immersive_btn.clicked.connect(self.open_immersive)
        if bl is not None:
            bl.insertWidget(bl.count() - 1, self.immersive_btn)

    # ---------------- 登录
    def open_login(self):
        from .netease_login_dialog import NeteaseLoginDialog

        dlg = NeteaseLoginDialog(self.win)
        if dlg.exec():
            self.qq.refresh_name()
            self.refresh()
            self.win.show_toast("网易云已登录", dlg.nickname, seconds=4)
            self.load_like()
        else:
            self.refresh()

    def open_wx_login(self):
        self.open_login()

    def logout(self):
        self.qq.logout()
        self._fill([], "")
        self.hint.setText("已退出网易云，点「搜索」或「推荐」开始")
        self.refresh()
        self.win.show_toast("已退出网易云", "登录信息已清除", seconds=4)

    def open_browser(self):
        from core.plat import open_path

        open_path("https://music.163.com")

    def refresh(self):
        super().refresh()
        self.wx_btn.hide()
        if hasattr(self, "like_btn"):
            self.like_btn.setVisible(True)
            self.like_btn.setText("  我喜欢")
            self.like_btn.setToolTip("同步手机网易云的「我喜欢的音乐」" if self.qq.logged_in
                                     else "先登录网易云再同步")

    def update_like_button(self):
        try:
            self.like_btn.setText("  我喜欢")
        except Exception:
            pass

    # ---------------- 歌曲封面（网易云给的是完整 URL）
    def load_cover(self, url, size, cb):
        if not url:
            cb(None)
            return
        key = (url, size)
        pm = self._cover_cache.get(key)
        if pm is not None:
            cb(pm)
            return
        name = hashlib.md5((url + str(size)).encode()).hexdigest() + ".jpg"
        path = Path(DATA_DIR) / "netease_covers" / name
        if path.exists():
            pm = QPixmap(str(path))
            if not pm.isNull():
                self._cover_cache[key] = pm
                cb(pm)
                return

        def _cb(data):
            pm = QPixmap()
            if data and pm.loadFromData(data):
                self._cover_cache[key] = pm
                cb(pm)

        job = run_job(lambda sig: self._fetch_cover(url, path))
        job.signals.done.connect(_cb)
        job.signals.error.connect(lambda _e: None)

    # ---------------- 我喜欢（与手机同步）
    def load_like(self):
        if not self.qq.logged_in:
            self.open_login()
            return
        self.hint.setText("正在同步「我喜欢」…")

        job = run_job(lambda sig: self.qq.like_songs())
        job.signals.done.connect(self._on_like)
        job.signals.error.connect(lambda e: self.hint.setText("同步失败：%s" % e))

    def _on_like(self, rows):
        if not rows:
            self.hint.setText("「我喜欢的音乐」取不到：手机端点过红心才有歌")
            return
        self._fill(rows, "")
        self.hint.setText("我喜欢 · 共 %d 首（与手机歌单同步）" % len(rows))
        self.win.show_toast("已同步我喜欢", "%d 首" % len(rows), seconds=3)

    # ---------------- 推荐（热歌榜）
    def load_recommend(self):
        self.hint.setText("正在拉取热歌榜…")

        job = run_job(lambda sig: self.qq.recommend())
        job.signals.done.connect(self._on_reco)
        job.signals.error.connect(lambda e: self.hint.setText("拉取失败：%s" % e))

    def _on_reco(self, rows):
        if not rows:
            self.hint.setText("热歌榜抓取失败，稍后再点一次")
            return
        self._fill(rows, "")
        self.hint.setText("热歌榜 · 共 %d 首，点「播放」开始听" % len(rows))

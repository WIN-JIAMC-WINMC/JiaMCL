"""主窗口：无边框圆角、侧边栏导航、页面栈。"""
import os
import sys

from PySide6.QtCore import (QEasingCurve, QPoint, QPropertyAnimation, Qt,
                            QTimer)
from PySide6.QtGui import (QColor, QLinearGradient, QPainter, QPainterPath,
                           QPixmap, QRadialGradient)
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFrame, QHBoxLayout,
                               QGraphicsOpacityEffect, QLabel, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from core import meta
from core.plat import IS_MAC
from core.config import APP_TITLE, VERSION, cfg

from .pages import DownloadPage, HomePage, JavaPage, ModsPage, SettingsPage
from .pages_extra import ContentPage, OnlinePage, SkinPage
from .instance_page import InstancePage
from .music_native import NativeQQPage
from . import theme as _theme
from .theme import (BORDER, INK, MUTED, PAGE_BG, PRIMARY, PRIMARY_DARK, Avatar,
                    Card, make_icon, with_shadow)
from .workers import run_job


def asset_path(name: str) -> str:
    base = getattr(sys, "_MEIPASS", None)
    if not base:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "assets", name)


def logo_pixmap(size: int) -> QPixmap:
    pm = QPixmap(asset_path("logo.png"))
    if pm.isNull():
        pm = QPixmap(size, size)
        pm.fill(QColor(PRIMARY))
        return pm
    return pm.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)


class Root(QWidget):
    """浅色圆角背景（纯色，不用渐变）。"""

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = self.rect().adjusted(0, 0, -1, -1)
        path = QPainterPath()
        path.addRoundedRect(rect.x(), rect.y(), rect.width(), rect.height(), 16, 16)
        if _theme.GLASS:
            g = QLinearGradient(rect.topLeft(), rect.bottomRight())
            g.setColorAt(0.0, QColor("#FFFFFF"))
            g.setColorAt(0.28, QColor(_theme.PRIMARY_SOFT).lighter(101))
            g.setColorAt(0.62, QColor(_theme.PRIMARY_SOFT).lighter(94))
            tint = QColor(_theme.PRIMARY_LIGHT)
            tint.setAlpha(150)
            g.setColorAt(1.0, tint)
            p.fillPath(path, g)
            p.setClipPath(path)
            # 左上大光斑
            spot = QRadialGradient(rect.width() * 0.14, rect.height() * 0.06,
                                   max(rect.width(), rect.height()) * 0.85)
            c1 = QColor(PRIMARY); c1.setAlpha(58)
            c2 = QColor(PRIMARY); c2.setAlpha(0)
            spot.setColorAt(0.0, c1)
            spot.setColorAt(1.0, c2)
            p.fillRect(rect, spot)
            # 右下冷光斑
            spot2 = QRadialGradient(rect.width() * 0.96, rect.height() * 0.96,
                                    max(rect.width(), rect.height()) * 0.8)
            d1 = QColor(_theme.PRIMARY_LIGHT); d1.setAlpha(92)
            d2 = QColor(_theme.PRIMARY_LIGHT); d2.setAlpha(0)
            spot2.setColorAt(0.0, d1)
            spot2.setColorAt(1.0, d2)
            p.fillRect(rect, spot2)
            # 斜向反光带
            band = QLinearGradient(rect.width() * 0.55, 0, rect.width() * 0.9, rect.height())
            b0 = QColor(255, 255, 255, 0)
            b1 = QColor(255, 255, 255, 120)
            b2 = QColor(255, 255, 255, 0)
            band.setColorAt(0.0, b0)
            band.setColorAt(0.45, b1)
            band.setColorAt(1.0, b2)
            p.fillRect(rect, band)
        else:
            p.fillPath(path, QColor(PAGE_BG))
        p.setPen(QColor("#E4E8EF"))
        p.drawPath(path)
        p.end()


class TitleBar(QWidget):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self._drag = None
        self.setFixedHeight(46)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(22, 0, 12, 0)
        lay.setSpacing(6)
        title = QLabel("JiaMCL  ·  MINECRAFT LAUNCHER")
        title.setStyleSheet("color:#98A2B3; font-size:10.5px; letter-spacing:1.5px;")
        lay.addWidget(title)
        lay.addStretch(1)
        self.account_btn = QPushButton("  登录")
        self.account_btn.setObjectName("Ghost")
        self.account_btn.setCursor(Qt.PointingHandCursor)
        self.account_btn.setIcon(make_icon("user", _theme.PRIMARY_DARK, 14))
        self.account_btn.setFixedHeight(28)
        self.account_btn.setToolTip("登录 / 注册 JiaMC 账号")
        self.account_btn.clicked.connect(win.open_account)
        lay.addWidget(self.account_btn)
        self.ai_btn = QPushButton("  AI 助手")
        self.ai_btn.setObjectName("Ghost")
        self.ai_btn.setCursor(Qt.PointingHandCursor)
        self.ai_btn.setIcon(make_icon("ai", _theme.PRIMARY_DARK, 14))
        self.ai_btn.setFixedHeight(28)
        self.ai_btn.setToolTip("内置 AI：聊天 / 翻译模组英文 / 启动排错（不用填 Key）")
        self.ai_btn.clicked.connect(win.open_ai)
        lay.addWidget(self.ai_btn)
        lay.addSpacing(4)
        lay.addSpacing(4)
        if not IS_MAC:  # macOS 交给系统标题栏的红绿灯
            self.btn_min = self._win_button("min")
            self.btn_close = self._win_button("close")
            self.btn_min.clicked.connect(win.showMinimized)
            self.btn_close.clicked.connect(win.close)
            lay.addWidget(self.btn_min)
            lay.addWidget(self.btn_close)

    def _win_button(self, name):
        b = QPushButton()
        b.setFixedSize(30, 30)
        b.setCursor(Qt.PointingHandCursor)
        b.setIcon(make_icon(name, "#98A2B3", 14))
        b.setStyleSheet(
            "QPushButton{background:transparent; border-radius:15px;}"
            "QPushButton:hover{background:#F1F3F7;}"
        )
        return b

    def mousePressEvent(self, event):  # noqa: N802
        if event.button() == Qt.LeftButton:
            self._drag = event.globalPosition().toPoint() - self.win.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):  # noqa: N802
        if self._drag is not None and event.buttons() & Qt.LeftButton:
            self.win.move(event.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, event):  # noqa: N802
        self._drag = None


class Sidebar(QWidget):
    ITEMS = [("启动", "play"), ("实例", "pack"), ("版本", "download"),
             ("资源", "mods"), ("音乐", "music"),
             ("联机", "globe"), ("皮肤", "user"), ("Java", "java"),
             ("设置", "settings")]

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.setFixedWidth(216)
        self.setObjectName("Sidebar")
        self.setStyleSheet(
            "#Sidebar{background:#FFFFFF;"
            "border-top-left-radius:16px; border-bottom-left-radius:16px;"
            "border-right:1px solid #EFF2F7;}"
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 22, 18, 18)
        lay.setSpacing(6)

        # Logo（图标 + 两行文字整体居中，文字在自身块内居中）
        logo_row = QHBoxLayout()
        logo_row.setSpacing(11)
        logo = QLabel()
        logo.setFixedSize(38, 38)
        logo.setAlignment(Qt.AlignCenter)
        logo.setPixmap(logo_pixmap(38))
        logo.setStyleSheet("background:transparent;")
        logo_row.addWidget(logo)
        text_box = QVBoxLayout()
        text_box.setSpacing(1)
        text_box.setContentsMargins(0, 0, 0, 0)
        self.name_label = QLabel(APP_TITLE)
        self.name_label.setStyleSheet(
            f"font-size:17px; font-weight:800; color:{_theme.PRIMARY}; letter-spacing:0.5px;")
        sub = QLabel("MINECRAFT LAUNCHER")
        sub.setStyleSheet("font-size:8px; color:#A6AEBB; letter-spacing:1.2px;")
        text_box.addWidget(self.name_label)
        text_box.addWidget(sub)
        logo_row.addLayout(text_box)
        logo_row.addStretch(1)
        lay.addLayout(logo_row)
        lay.addSpacing(22)

        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons = []
        for idx, (text, icon) in enumerate(self.ITEMS):
            b = QPushButton("   " + text)
            b.setObjectName("NavItem")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setIcon(make_icon(icon, "#8B95A3", 18))
            b.clicked.connect(lambda _=False, i=idx: self.win.goto_page(i))
            b.toggled.connect(
                lambda checked, bb=b, nm=icon: bb.setIcon(
                    make_icon(nm, PRIMARY_DARK if checked else "#8B95A3", 18)
                )
            )
            self.group.addButton(b, idx)
            lay.addWidget(b)
            self.buttons.append(b)
        self.buttons[0].setChecked(True)

        lay.addStretch(1)

        # 用户卡片
        card = Card(soft=False, shadow=False, radius=12, fill="#FAFBFC", border="#EFF2F7")
        cl = QHBoxLayout(card)
        cl.setContentsMargins(11, 10, 11, 10)
        cl.setSpacing(9)
        self.avatar = Avatar("S", 34)
        cl.addWidget(self.avatar)
        box = QVBoxLayout()
        box.setSpacing(0)
        self.user_label = QLabel("Steve")
        self.user_label.setStyleSheet("font-size:12.5px; font-weight:600;")
        self.mode_label = QLabel("离线登录")
        self.mode_label.setStyleSheet("font-size:10px; color:#98A2B3;")
        box.addWidget(self.user_label)
        box.addWidget(self.mode_label)
        cl.addLayout(box)
        cl.addStretch(1)
        lay.addWidget(card)
        lay.addSpacing(8)
        ver = QLabel(f"v{VERSION} · 不分发游戏文件")
        ver.setAlignment(Qt.AlignCenter)
        ver.setWordWrap(True)
        ver.setStyleSheet("color:#B6BEC9; font-size:9.5px;")
        lay.addWidget(ver)

    def refresh_user(self):
        acc = cfg.get("account") or {}
        if acc.get("access_token") and acc.get("uuid"):
            name = acc.get("name") or "Player"
            if (acc.get("type") or "").lower() == "authlib":
                self.mode_label.setText(f"{acc.get('server') or '外置登录'} 正版")
            else:
                self.mode_label.setText("微软正版")
        else:
            name = cfg.get("username") or "Steve"
            self.mode_label.setText("离线登录")
        self.user_label.setText(name)
        self.avatar.setText_initial(name)
        self._load_skin(acc)

    def _load_skin(self, acc):
        uuid = (acc or {}).get("uuid") or ""
        if not (acc or {}).get("access_token") or not uuid:
            self.avatar.clear_pixmap()
            return
        from core import skin as skin_api

        job = run_job(lambda sig: skin_api.ensure_head(
            uuid, acc.get("name") or "", acc.get("skin") or "",
            api_root=acc.get("api_root") or ""))
        job.signals.done.connect(lambda p: self.avatar.set_pixmap_path(p) if p else None)
        job.signals.error.connect(lambda _e: None)

    def retint(self):
        self.name_label.setStyleSheet(
            f"font-size:17px; font-weight:800; color:{_theme.PRIMARY}; letter-spacing:0.5px;")
        for idx, (_, icon) in enumerate(self.ITEMS):
            b = self.buttons[idx]
            b.setIcon(make_icon(icon, PRIMARY_DARK if b.isChecked() else "#8B95A3", 18))

    def select(self, index):
        if 0 <= index < len(self.buttons):
            self.buttons[index].setChecked(True)


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_TITLE)
        if IS_MAC:
            # macOS：保留系统标题栏，红绿灯 / 全屏都走原生
            self.setWindowFlags(Qt.Window)
        else:
            self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
            self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(1200, 770)
        self.setMinimumSize(980, 640) if IS_MAC else self.setMinimumSize(1080, 700)
        scr = QApplication.primaryScreen()
        if scr is not None:
            g = scr.availableGeometry()
            w = max(self.minimumWidth(), min(1200, g.width() - 80))
            h = max(self.minimumHeight(), min(770, g.height() - 80))
            self.resize(w, h)
            self.move(g.x() + (g.width() - w) // 2, g.y() + (g.height() - h) // 2)

        self.manifest = None
        self._toasts = []
        self._progress_toasts = {}
        self._manifest_loading = False
        self._manifest_cbs = []

        outer = QVBoxLayout(self)
        if IS_MAC:
            outer.setContentsMargins(0, 0, 0, 0)
        else:
            outer.setContentsMargins(14, 14, 14, 14)
        self.root = Root()
        with_shadow(self.root, blur=24, dy=6, color=(90, 105, 130, 40))
        outer.addWidget(self.root)

        v = QVBoxLayout(self.root)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.titlebar = TitleBar(self)
        v.addWidget(self.titlebar)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        v.addLayout(body, 1)

        self.sidebar = Sidebar(self)
        body.addWidget(self.sidebar)

        content = QWidget()
        cl = QVBoxLayout(content)
        cl.setContentsMargins(22, 6, 22, 18)
        cl.setSpacing(0)
        body.addWidget(content, 1)

        self.stack = QStackedWidget()
        cl.addWidget(self.stack)

        self.home = HomePage(self)
        self.instances = InstancePage(self)
        self.download = DownloadPage(self)
        self.content = ContentPage(self)
        self.music_page = NativeQQPage(self)
        from .music_163 import NeteasePage
        self.netease_page = NeteasePage(self)
        from .music_hub import MusicHub
        self.music_hub = MusicHub(self, self.music_page, self.netease_page)
        self.online = OnlinePage(self)
        self.skin = SkinPage(self)
        self.java_page = JavaPage(self)
        self.settings = SettingsPage(self)
        for page in (self.home, self.instances, self.download, self.content,
                     self.music_hub, self.online, self.skin,
                     self.java_page, self.settings):
            self.stack.addWidget(page)

        self.sidebar.refresh_user()
        self.refresh_site_account()
        self.ensure_manifest()
        self._init_music()
        # 启动 2 秒后静默查一次新版本（设置过服务器地址才查）
        self._updating = False
        self._upd_job = None
        QTimer.singleShot(2000, lambda: self.check_update(silent=True))

    # ---------- 本地音乐浮标 ----------
    def _init_music(self):
        from .music import MusicDot, ensure_music_dir

        self.music = MusicDot(self)
        self.music.hide()
        self._place_music()
        # 在线音乐接到浮标：进度环 / 左键暂停 / 右键下一首共用
        for pg in (self.music_page, getattr(self, 'netease_page', None)):
            try:
                self.music.attach_online(pg)
            except Exception:
                pass

        # 右下角 AI 悬浮按钮（头像图标，可拖动，单击开 AI 页）
        try:
            from .ai_dot import AIDot
            self.ai_dot = AIDot(self)
            self.ai_dot.place_default()
            self.ai_dot.raise_()
        except Exception:
            self.ai_dot = None

        # 第一次启动就把目录建出来（默认 C:\\JiaMC音乐），用户自己改过的目录优先
        folder = ensure_music_dir()
        if cfg.get("music_enabled"):
            if self.music.start(folder):
                self.music.raise_()

    # ---------- 账号 / 更新 ----------
    def refresh_site_account(self):
        from core import account as _acc
        if _acc.is_logged_in():
            self.titlebar.account_btn.setText("  " + str(_acc.current().get("username")))
        else:
            self.titlebar.account_btn.setText("  登录")

    def open_ai(self, seed_text=""):
        """打开内置 AI 助手。"""
        from .ai_dialog import AIAssistantDialog
        dlg = AIAssistantDialog(self, seed_text=seed_text)
        dlg.exec()

    def open_account(self):
        from .account_dialog import SiteAccountDialog
        dlg = SiteAccountDialog(self)
        if dlg.exec():
            self.refresh_site_account()
            self.show_toast("账号登录成功")

    def check_update(self, silent=False):
        base = cfg.get("server_base") or ""
        if not base:
            if not silent:
                self.show_toast("先去 设置 → 服务器与服务 填服务器地址")
            return
        if getattr(self, "_updating", False):
            return
        self._updating = True

        from core.update import check
        job = run_job(lambda _sig: check(base))
        self._upd_job = job

        def done(res):
            self._updating = False
            res = res or {}
            if not res.get("ok"):
                if not silent:
                    self.show_toast("检查更新失败：" + str(res.get("error")))
                return
            if not res.get("need"):
                if not silent:
                    self.show_toast(f"已是最新版本 v{res.get('current')}")
                return
            if cfg.get("update_skip") == res.get("version"):
                return
            from .update_dialog import UpdateDialog
            dlg = UpdateDialog(self, res)
            if not dlg.exec():
                cfg["update_skip"] = res.get("version")
                cfg.save()

        def fail(msg):
            self._updating = False
            if not silent:
                self.show_toast("检查更新失败：" + str(msg))

        job.signals.done.connect(done)
        job.signals.error.connect(fail)

    def _place_music(self):
        if not hasattr(self, "music"):
            return
        extra = 0
        try:
            if self.stack.currentWidget() is getattr(self, "music_page", None):
                extra = 66   # 音乐页底部有播放条，浮标往上让开
        except Exception:
            extra = 0
        self.music.move(self.width() - self.music.width() - 34,
                        self.height() - self.music.height() - 34 - extra)

    def music_toggle(self, enabled, folder=None):
        """设置页调用：开 / 关本地音乐。目录留空就用默认目录。"""
        from .music import ensure_music_dir

        folder = (folder or "").strip() or ensure_music_dir()
        if enabled:
            if self.music.start(folder):
                self._place_music()
                self.music.raise_()
                return True
            return False
        self.music.stop()
        return False

    # ---------- 右下角提示 ----------
    def show_toast(self, title, text="", seconds=4):
        from .toast import Toast
        try:
            t = Toast(self, title, text, seconds=seconds)
        except Exception:
            return
        self._toasts.append(t)
        self._layout_toasts()
        t.show()
        t.raise_()

    def progress_toast(self, key, title, text="0%"):
        """右下角常驻进度提示，同一个 key 复用同一个浮层。"""
        from .toast import Toast
        t = self._progress_toasts.get(key)
        if t is not None:
            t.update_text(text)
            return t
        try:
            t = Toast(self, title, text, seconds=3600)
        except Exception:
            return None
        self._progress_toasts[key] = t
        self._toasts.append(t)
        self._layout_toasts()
        t.show()
        t.raise_()
        return t

    def finish_progress(self, key, text="", seconds=4):
        """把进度浮层转成完成提示，若干秒后消失。"""
        from PySide6.QtCore import QTimer
        t = self._progress_toasts.pop(key, None)
        if t is None:
            self.show_toast("下载完成", text, seconds=seconds)
            return
        t.update_text(text)
        t.show()
        QTimer.singleShot(max(800, int(seconds * 1000)), t._fade_out)

    def _drop_toast(self, t):
        try:
            self._toasts.remove(t)
        except ValueError:
            pass
        for k, v in list(self._progress_toasts.items()):
            if v is t:
                self._progress_toasts.pop(k, None)
        self._layout_toasts()

    def _layout_toasts(self):
        w = self.width()
        h = self.height()
        y = h - 26
        for t in reversed(self._toasts):
            try:
                t.adjustSize()
            except Exception:
                pass
            x = w - t.width() - 30
            y -= t.height()
            t.move(max(10, x), max(10, y))
            y -= 10

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        if self._toasts:
            self._layout_toasts()
        self._place_music()
        dot = getattr(self, 'ai_dot', None)
        if dot is not None:
            dot.move(dot._clamp(dot.pos()))
            dot.raise_()

    # ---------- 目录切换 ----------
    def refresh_all(self):
        try:
            self.home.refresh()
        except Exception:
            pass
        for page in (self.instances, self.download, self.content, self.online, self.skin):
            try:
                if hasattr(page, "reload"):
                    page.reload()
                else:
                    page.refresh()
            except Exception:
                pass

    # ---------- 页面切换 ----------
    def retheme(self):
        if hasattr(self, "sidebar"):
            self.sidebar.retint()
        for page in ("home", "settings", "music_page"):
            obj = getattr(self, page, None)
            if obj is not None and hasattr(obj, "retheme"):
                try:
                    obj.retheme()
                except Exception:
                    pass
        if hasattr(self, "music"):
            self.music.update()   # 浮标配色跟着主题走
        for w in self.findChildren(Card):
            w.update()
        self.update()

    def _fade_in(self, page):
        """切页淡入，让界面更有灵动弹入感。"""
        if page is None:
            return
        try:
            eff = QGraphicsOpacityEffect(page)
            page.setGraphicsEffect(eff)
            anim = QPropertyAnimation(eff, b"opacity", page)
            anim.setDuration(240)
            anim.setStartValue(0.35)
            anim.setEndValue(1.0)
            anim.setEasingCurve(QEasingCurve.OutCubic)
            anim.finished.connect(lambda: page.setGraphicsEffect(None))
            page._fade_anim = anim
            anim.start()
        except Exception:
            pass

    # ================= AI 操作层：让 AI 能直接驱动启动器 =================
    AI_PAGES = {"首页": 0, "启动": 0, "实例": 1, "版本": 2, "下载": 2,
                "资源": 3, "模组": 3, "音乐": 4, "联机": 5, "皮肤": 6,
                "java": 7, "Java": 7, "设置": 8}

    def ai_help(self) -> str:
        return ("我能直接操作启动器：\n"
                "· 打开/切到某页（首页、实例、版本、资源、音乐、联机、皮肤、Java、设置）\n"
                "· 启动游戏 / 关掉游戏\n"
                "· 搜模组 xxx、下一首、暂停 / 继续播放\n"
                "· 换主题（樱粉/雾蓝/薄荷/暖沙）、开/关灵动视效\n"
                "· 检查更新、打开官网、打开音乐目录\n"
                "· 切 QQ 音乐 / 网易云音乐、同步我喜欢")

    def ai_action(self, text: str):
        """返回 (是否已处理, 回复文本)。"""
        q = (text or "").strip()
        low = q.lower()
        if not q:
            return False, ""
        if any(k in q for k in ("你能做什么", "会什么", "能干什么", "帮助", "help")):
            return True, self.ai_help()

        # 页面跳转
        for name, idx in self.AI_PAGES.items():
            if ("打开" in q or "进入" in q or "切到" in q or "去" in q
                    or "回到" in q) and name.lower() in low:
                self.goto_page(idx)
                return True, "已切到「%s」页。" % name

        if any(k in q for k in ("启动游戏", "开游戏", "开始游戏", "进游戏")):
            self.goto_page(0)
            self.home.on_launch()
            return True, "已开始启动游戏，进度看首页的进度条。"

        if any(k in q for k in ("关闭游戏", "关掉游戏", "结束游戏", "杀进程")):
            self.home.kill_game()
            return True, "已尝试结束游戏进程。"

        if "下一首" in q or "next" in low:
            self.music_page.next_track()
            return True, "已切到下一首。"

        if "暂停" in q or "暂" == q:
            self.music_page.toggle_play()
            return True, "已切换播放/暂停。"

        if "继续播放" in q or "播放" in q and "音乐" in q:
            self.goto_page(4)
            return True, "已切到音乐页。"

        if "qq音乐" in low or "QQ音乐" in q:
            self.goto_page(4)
            self.music_hub.show_tab(0)
            return True, "已切到 QQ 音乐。"
        if "网易云" in q:
            self.goto_page(4)
            self.music_hub.show_tab(1)
            return True, "已切到网易云音乐。"

        if "我喜欢" in q or "同步" in q and "红心" in q:
            self.goto_page(4)
            self.music_hub.show_tab(1)
            self.netease_page.load_like()
            return True, "正在同步「我喜欢」歌单。"

        for key, name in (("樱粉", "sakura"), ("雾蓝", "mist"),
                          ("薄荷", "mint"), ("暖沙", "dune")):
            if key in q or name in low:
                self.settings.apply_theme(name)
                return True, "配色已换成%s。" % key

        if "灵动视效" in q or "玻璃" in q:
            on = not ("关" in q or "off" in low)
            _theme.set_glass(on)
            cfg["glass"] = bool(on)
            cfg.save()
            if hasattr(self.settings, "_sync_glass_btn"):
                self.settings._sync_glass_btn()
            return True, "灵动视效已%s。" % ("开启" if on else "关闭")

        if "检查更新" in q or "更新" in q and "检查" in q:
            self.settings.check_update_now()
            return True, "已开始检查新版本。"

        if "官网" in q:
            self.settings.open_website()
            return True, "已打开官网。"

        if "音乐目录" in q:
            self.settings.open_music_dir()
            return True, "已打开本地音乐目录。"

        # 搜模组 / 版本
        for pre in ("搜模组", "搜索模组", "找模组", "搜资源"):
            if pre in q:
                kw = q.split(pre, 1)[1].strip(" ：:，,")
                if kw:
                    self.goto_page(3)
                    self.content.search.setText(kw)
                    self.content.do_search()
                    return True, "已在资源页搜索「%s」。" % kw
                self.goto_page(3)
                return True, "已打开资源页，直接输入关键词搜吧。"

        if "安装" in q and ("版本" in q or "forge" in low or "fabric" in low):
            self.goto_page(2)
            return True, "已打开版本页，选好版本点「安装」。" 

        return False, ""

    def goto_page(self, index):
        if index < 0 or index >= self.stack.count():
            return
        self.stack.setCurrentIndex(index)
        self.sidebar.select(index)
        self._fade_in(self.stack.widget(index))
        self._place_music()
        page = self.stack.widget(index)
        try:
            if page is self.home:
                self.home.refresh()
            elif page is self.instances:
                self.instances.refresh()
            elif page is self.download:
                if not self.manifest:
                    self.ensure_manifest(lambda _: self.download.rebuild())
            elif page is self.content:
                self.content.refresh()
            elif page is self.music_hub:
                self.music_hub.refresh()
            elif page is self.online:
                self.online.refresh()
            elif page is self.skin:
                self.skin.refresh()
            elif page is self.java_page:
                self.java_page.refresh()
        except Exception:
            pass

    # ---------- 版本清单 ----------
    def ensure_manifest(self, callback=None):
        if self.manifest:
            if callback:
                callback(self.manifest)
            return
        if callback:
            self._manifest_cbs.append(callback)
        if self._manifest_loading:
            return
        self._manifest_loading = True
        use_mirror = bool(cfg.get("use_mirror", True))

        def work(sig):
            return meta.fetch_manifest(use_mirror=use_mirror)

        job = run_job(work)
        job.signals.done.connect(self._manifest_ok)
        job.signals.error.connect(self._manifest_fail)

    def _manifest_ok(self, data):
        self.manifest = data
        self._manifest_loading = False
        cbs, self._manifest_cbs = self._manifest_cbs, []
        for cb in cbs:
            try:
                cb(data)
            except Exception:
                pass

    def _manifest_fail(self, msg):
        self._manifest_loading = False
        self.home.append_log("[版本列表] " + msg)
        cbs, self._manifest_cbs = self._manifest_cbs, []
        for cb in cbs:
            try:
                cb(None)
            except Exception:
                pass

    def closeEvent(self, event):  # noqa: N802
        cfg.save()
        super().closeEvent(event)
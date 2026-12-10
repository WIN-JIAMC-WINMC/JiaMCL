"""主界面各页面。"""
import datetime
import os
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
                               QProgressBar, QPushButton, QScrollArea, QSlider,
                               QSizePolicy, QVBoxLayout, QWidget)

from core.plat import open_path
from core import install, java as java_api, launch, meta
from core import mods as mods_api
from core import skin as skin_api
from core import sysinfo
from core.config import DEFAULT_SERVER_BASE, VERSION, cfg
from core.net import human_size

from .theme import (BORDER, MUTED, PRIMARY, PRIMARY_DARK, PRIMARY_SOFT, Avatar,
                    Badge, Card, GradientCard, HLine, icon_button, label,
                    make_icon, theme_names)
from . import theme as _theme
from .music import ROOT_DIR_NAME, default_music_dir
from .workers import log_to, progress_to, run_job


def _greeting() -> str:
    h = datetime.datetime.now().hour
    if h < 6:
        return "夜深了"
    if h < 11:
        return "早上好"
    if h < 14:
        return "中午好"
    if h < 18:
        return "下午好"
    return "晚上好"


class ProgressPanel(Card):
    def __init__(self, title="任务进度", parent=None):
        super().__init__(parent, soft=True, shadow=False)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(8)
        head = QHBoxLayout()
        self.title = label(title, "H3")
        self.detail = label("", "MutedSm")
        head.addWidget(self.title)
        head.addStretch(1)
        head.addWidget(self.detail)
        lay.addLayout(head)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        self.bar.setFixedHeight(10)
        lay.addWidget(self.bar)
        self.hide()
        self._win = None
        self._toast_key = ""

    def begin(self, title):
        self.title.setText(title)
        self.detail.setText("")
        self.bar.setValue(0)
        self.show()
        self._toast_key = f"panel-{id(self)}"
        try:
            if self._win is not None:
                self._win.progress_toast(self._toast_key, title, "准备中…")
        except Exception:
            pass

    def update_progress(self, pct, text=""):
        self.bar.setValue(pct)
        if text:
            self.detail.setText(text)
        try:
            if self._win is not None and self._toast_key:
                self._win.progress_toast(self._toast_key, self.title.text(),
                                        f"{int(pct)}%  {text}".strip())
        except Exception:
            pass

    def finish(self, text="完成"):
        self.bar.setValue(100)
        self.detail.setText(text)
        try:
            if self._win is not None and self._toast_key:
                self._win.finish_progress(self._toast_key, text, seconds=4)
                self._toast_key = ""
        except Exception:
            pass


# ---------------------------------------------------------------- 启动页
class HomePage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        left = QVBoxLayout()
        left.setSpacing(16)
        right = QVBoxLayout()
        right.setSpacing(16)
        root.addLayout(left, 13)
        root.addLayout(right, 8)

        # Hero
        self.hero = GradientCard()
        self.hero.setMinimumHeight(172)
        hv = QVBoxLayout(self.hero)
        hv.setContentsMargins(28, 24, 28, 22)
        hv.setSpacing(6)

        self.greet = QLabel("你好")
        self.greet.setStyleSheet("color:#1F2937; font-size:21px; font-weight:700;")
        self.hint = QLabel("挑一个版本，点一下就能进入方块世界")
        self.hint.setStyleSheet("color:#8B95A3; font-size:12.5px;")
        hv.addWidget(self.greet)
        hv.addWidget(self.hint)
        hv.addStretch(1)

        row = QHBoxLayout()
        row.setSpacing(10)
        self.version_combo = QComboBox()
        self.version_combo.setMinimumWidth(210)
        self.version_combo.setFixedHeight(46)
        self.version_combo.setStyleSheet(
            "QComboBox{background:#FFFFFF; border:1px solid #E3E8EF; border-radius:10px;"
            "padding:0 14px; color:#1F2937; font-weight:600; font-size:13px;}"
            "QComboBox::drop-down{border:none; width:26px;}"
        )
        self.launch_btn = QPushButton("启动游戏")
        self.launch_btn.setCursor(Qt.PointingHandCursor)
        self.launch_btn.setFixedHeight(46)
        self.launch_btn.setMinimumWidth(170)
        self.launch_btn.setStyleSheet(self._launch_qss())
        self.launch_btn.clicked.connect(self.on_launch)
        self.kill_btn = QPushButton("关闭游戏")
        self.kill_btn.setCursor(Qt.PointingHandCursor)
        self.kill_btn.setFixedHeight(46)
        self.kill_btn.setMinimumWidth(96)
        self.kill_btn.setVisible(False)
        self.kill_btn.setStyleSheet(self._kill_qss())
        self.kill_btn.clicked.connect(self.kill_game)
        row.addWidget(self.version_combo)
        row.addWidget(self.launch_btn)
        row.addWidget(self.kill_btn)
        row.addStretch(1)
        hv.addLayout(row)

        self.bar = QProgressBar()
        self.bar.setFixedHeight(8)
        self.bar.setVisible(False)
        self.bar.setStyleSheet(self._bar_qss())
        self.status = QLabel("")
        self.status.setStyleSheet("color:#8B95A3; font-size:11.5px;")
        hv.addWidget(self.bar)
        hv.addWidget(self.status)
        left.addWidget(self.hero)

        # 日志
        logcard = Card()
        lv = QVBoxLayout(logcard)
        lv.setContentsMargins(18, 14, 18, 16)
        lv.setSpacing(10)
        head = QHBoxLayout()
        head.addWidget(label("运行日志", "H2"))
        head.addStretch(1)
        clear = QPushButton("清空")
        clear.setObjectName("Soft")
        clear.setCursor(Qt.PointingHandCursor)
        clear.clicked.connect(lambda: self.log_view.clear())
        head.addWidget(clear)
        lv.addLayout(head)
        self.log_view = QPlainTextEdit()
        self.log_view.setObjectName("Log")
        self.log_view.setReadOnly(True)
        self.log_view.setMinimumHeight(160)
        self.log_view.setPlaceholderText("这里会显示安装与启动的实时日志…")
        lv.addWidget(self.log_view)
        left.addWidget(logcard, 1)

        # 右栏：账户
        acc = Card()
        av = QHBoxLayout(acc)
        av.setContentsMargins(18, 16, 18, 16)
        av.setSpacing(12)
        self.avatar = Avatar("S", 46)
        av.addWidget(self.avatar)
        info = QVBoxLayout()
        info.setSpacing(2)
        self.name_label = label("Steve", "H2")
        self.mode_label = label("离线模式", "MutedSm")
        info.addWidget(self.name_label)
        info.addWidget(self.mode_label)
        av.addLayout(info)
        av.addStretch(1)
        self.switch_btn = QPushButton("切换")
        self.switch_btn.setObjectName("Soft")
        self.switch_btn.setFixedWidth(52)
        self.switch_btn.setCursor(Qt.PointingHandCursor)
        self.switch_btn.setToolTip("多账号管理与切换")
        self.switch_btn.clicked.connect(self.open_accounts)
        av.addWidget(self.switch_btn)
        self.login_btn = QPushButton("微软登录")
        self.login_btn.setObjectName("Ghost")
        self.login_btn.setCursor(Qt.PointingHandCursor)
        self.login_btn.clicked.connect(self.on_account_click)
        av.addWidget(self.login_btn)
        right.addWidget(acc)

        # 右栏：运行环境
        env = Card()
        ev = QVBoxLayout(env)
        ev.setContentsMargins(18, 16, 18, 18)
        ev.setSpacing(14)
        ev.addWidget(label("运行环境", "H2"))
        self.row_versions = self._stat_row(ev, "已安装版本", "0")
        self.row_java = self._stat_row(ev, "Java", "未检测")
        self.row_mem = self._stat_row(ev, "分配内存", "4 GB")
        self.row_cpu = self._stat_row(ev, "CPU 占用", "—")
        self.row_ram = self._stat_row(ev, "内存占用", "—")
        ev.addWidget(HLine())
        open_dir = QPushButton("  打开游戏目录")
        open_dir.setObjectName("Ghost")
        open_dir.setIcon(make_icon("folder", PRIMARY_DARK, 16))
        open_dir.setCursor(Qt.PointingHandCursor)
        open_dir.clicked.connect(lambda: self._open_dir())
        ev.addWidget(open_dir)
        right.addWidget(env)

        # 右栏：快捷入口
        quick = Card()
        qv = QVBoxLayout(quick)
        qv.setContentsMargins(18, 16, 18, 18)
        qv.setSpacing(9)
        qv.addWidget(label("快捷入口", "H2"))
        for text, icon, page in (("下载新版本", "download", 2),
                                 ("浏览模组", "mods", 3),
                                 ("QQ 音乐", "music", 4),
                                 ("管理 Java", "java", 7)):
            b = QPushButton("  " + text)
            b.setObjectName("Ghost")
            b.setIcon(make_icon(icon, PRIMARY_DARK, 16))
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, p=page: self.win.goto_page(p))
            qv.addWidget(b)
        right.addWidget(quick)
        right.addStretch(1)

        self._proc = None
        self.refresh()

    def _stat_row(self, layout, name, value):
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(label(name, "Muted"))
        row.addStretch(1)
        val = label(value, "H3")
        row.addWidget(val)
        layout.addLayout(row)
        return val

    def _open_dir(self):
        try:
            open_path(cfg.game_dir)
        except Exception:
            pass

    # ---------------- 账号 ----------------
    def refresh_account(self):
        acc = cfg.get("account") or {}
        if acc.get("access_token") and acc.get("uuid"):
            name = acc.get("name") or "Player"
            self.name_label.setText(name)
            if (acc.get("type") or "").lower() == "authlib":
                self.mode_label.setText(f"{acc.get('server') or '外置登录'} 正版")
            else:
                self.mode_label.setText("微软正版")
            self.avatar.setText_initial(name)
            self._load_skin(acc)
            self.login_btn.setText("退出登录")
            self.login_btn.setObjectName("Ghost")
        else:
            name = cfg.get("username") or "Steve"
            self.name_label.setText(name)
            self.mode_label.setText("离线模式")
            self.avatar.setText_initial(name)
            self.avatar.clear_pixmap()
            self.login_btn.setText("登录账号")
            self.login_btn.setObjectName("Primary")
        self.login_btn.style().unpolish(self.login_btn)
        self.login_btn.style().polish(self.login_btn)

    def _load_skin(self, acc):
        uuid = acc.get("uuid") or ""
        if not uuid:
            return
        name = acc.get("name") or ""
        url = acc.get("skin") or ""
        root = acc.get("api_root") or ""
        job = run_job(lambda sig: skin_api.ensure_head(uuid, name, url, api_root=root))
        job.signals.done.connect(self._on_skin)
        job.signals.error.connect(lambda _e: None)

    def _on_skin(self, path):
        if path:
            self.avatar.set_pixmap_path(path)

    def open_accounts(self):
        from .dialogs import AccountDialog
        AccountDialog(self.win).exec()
        self.refresh_account()

    def on_account_click(self):
        from .msa_dialog import MSALoginDialog

        if (cfg.get("account") or {}).get("access_token"):
            from PySide6.QtWidgets import QMessageBox
            acc_now = cfg.get("account") or {}
            is_ext = (acc_now.get("type") or "").lower() == "authlib"
            ok = QMessageBox.question(
                self, "退出登录",
                "确定退出外置账号，切回离线模式吗？" if is_ext
                else "确定退出微软账号，切回离线模式吗？")
            if ok == QMessageBox.Yes:
                from core import auth
                auth.logout()
                self.append_log("[账号] 已退出外置账号" if is_ext else "[账号] 已退出微软账号")
                self.refresh()
                if hasattr(self.win, "sidebar"):
                    self.win.sidebar.refresh_user()
            return

        dlg = MSALoginDialog(self.win)
        if dlg.exec() and dlg.account:
            acc = dlg.account
            self.append_log(f"[账号] 微软登录成功：{acc.get('name')} ({acc.get('uuid')})")
            self.refresh()
            if hasattr(self.win, "sidebar"):
                self.win.sidebar.refresh_user()
        else:
            self.append_log("[账号] 登录未完成")
            self.refresh()

    def append_log(self, text):
        self.log_view.appendPlainText(text)
        self.log_view.verticalScrollBar().setValue(
            self.log_view.verticalScrollBar().maximum()
        )

    def refresh(self):
        name = cfg.get("username") or "Steve"
        self.greet.setText(f"{_greeting()}，{name}")
        self.name_label.setText(name)
        self.avatar.setText_initial(name)
        self.refresh_account()

        installed = install.installed_versions()
        cur = self.version_combo.currentData()
        self.version_combo.blockSignals(True)
        self.version_combo.clear()
        for item in installed:
            self.version_combo.addItem(item["id"], item["id"])
        self.version_combo.blockSignals(False)

        if installed:
            idx = 0
            wanted = cur or cfg.get("last_version")
            for i, item in enumerate(installed):
                if item["id"] == wanted:
                    idx = i
                    break
            self.version_combo.setCurrentIndex(idx)
            self.launch_btn.setEnabled(True)
        else:
            self.version_combo.addItem("暂无已安装版本", None)
            self.launch_btn.setEnabled(False)
            self.status.setText("先去「版本」页面下载一个版本吧")

        self.row_versions.setText(str(len(installed)))
        javas = java_api.detect_javas()
        if javas:
            self.row_java.setText(f"Java {javas[0]['major']}")
        else:
            self.row_java.setText("未检测到")
        self.row_mem.setText(f"{int(cfg.get('memory_mb', 4096)) // 1024} GB")
        self._update_sysinfo()
        if not getattr(self, "_sys_timer", None):
            self._sys_timer = QTimer(self)
            self._sys_timer.setInterval(2000)
            self._sys_timer.timeout.connect(self._update_sysinfo)
            self._sys_timer.start()

    def _update_sysinfo(self):
        try:
            cpu = sysinfo.cpu_percent()
            mem = sysinfo.memory()
            self.row_cpu.setText(f"{cpu:.0f}%")
            self.row_ram.setText(
                f"{mem['used']:.1f} / {mem['total']:.0f} GB ({mem['percent']:.0f}%)")
        except Exception:
            pass

    # ---------- 强调色跟着主题走 ----------
    def _launch_qss(self):
        from PySide6.QtGui import QColor

        from . import theme as _theme

        p = QColor(_theme.PRIMARY)
        return (
            f"QPushButton{{background:{p.name()}; color:#FFFFFF; border-radius:10px;"
            "font-size:14px; font-weight:600; padding:0 26px;}"
            f"QPushButton:hover{{background:{p.lighter(112).name()};}}"
            f"QPushButton:pressed{{background:{QColor(_theme.PRIMARY_DARK).name()};}}"
            f"QPushButton:disabled{{background:{p.lighter(155).name()}; color:#FFFFFF;}}"
        )

    def _kill_qss(self):
        from PySide6.QtGui import QColor

        from . import theme as _theme

        p = QColor(_theme.PRIMARY)
        return (
            f"QPushButton{{background:#FFFFFF; color:{p.name()};"
            f"border:1.5px solid {p.lighter(150).name()};"
            "border-radius:10px; font-size:13.5px; font-weight:600; padding:0 20px;}"
            f"QPushButton:hover{{background:{QColor(_theme.PRIMARY_SOFT).name()};"
            f"border-color:{p.name()};}}"
            f"QPushButton:pressed{{background:{p.lighter(172).name()};}}"
        )

    def _bar_qss(self):
        from PySide6.QtGui import QColor

        from . import theme as _theme

        return ("QProgressBar{background:#EAEDF2; border:none; border-radius:4px;}"
                f"QProgressBar::chunk{{background:{QColor(_theme.PRIMARY).name()};"
                "border-radius:4px;}")

    def retheme(self):
        """主题切换后重新上色（启动按钮、关闭按钮、进度条）。"""
        try:
            self.launch_btn.setStyleSheet(self._launch_qss())
            self.kill_btn.setStyleSheet(self._kill_qss())
            self.bar.setStyleSheet(self._bar_qss())
        except Exception:
            pass

    def on_launch(self):
        vid = self.version_combo.currentData()
        if not vid:
            return
        cfg["last_version"] = vid
        cfg.save()
        self.launch_btn.setEnabled(False)
        self.launch_btn.setText("启动中…")
        self.bar.setVisible(True)
        self.bar.setValue(0)
        self.status.setText("准备中…")
        self.append_log(f"——— 启动 {vid} ———")
        use_mirror = bool(cfg.get("use_mirror", True))
        memory = int(cfg.get("memory_mb", 4096))

        def work(sig):
            log = log_to(sig)
            prog = progress_to(sig)
            if not install.is_installed(vid):
                log("该版本尚未安装，开始自动安装")
                install.install_version(vid, on_progress=prog, on_log=log,
                                        use_mirror=use_mirror)
            proc = launch.launch(
                vid, on_log=log,
                on_exit=lambda code: sig.exited.emit(code),
                memory_mb=memory,
            )
            return proc

        job = run_job(work)
        job.signals.log.connect(self.append_log)
        job.signals.progress.connect(self._on_progress)
        job.signals.error.connect(self._on_error)
        job.signals.exited.connect(self._on_exit)
        job.signals.done.connect(self._on_launched)

    def _on_launched(self, proc):
        self.bar.setValue(0)
        self.bar.setVisible(False)
        self.status.setText("游戏运行中，退出时这里会自动更新")
        self.launch_btn.setEnabled(True)
        self.launch_btn.setText("启动游戏")
        self.kill_btn.setVisible(True)
        self.append_log("游戏已启动，跑完想关就直接点「关闭游戏」")

    def kill_game(self):
        from core import launch as launch_mod
        self.kill_btn.setEnabled(False)
        self.kill_btn.setText("正在关闭…")
        ok = launch_mod.stop_game()
        self.append_log("已强制关闭游戏" if ok else "没有正在运行的游戏进程")
        self.kill_btn.setEnabled(True)
        self.kill_btn.setText("关闭游戏")
        if ok:
            QTimer.singleShot(1200, lambda: self.kill_btn.setVisible(False))
        else:
            self.kill_btn.setVisible(False)

    def _on_progress(self, pct, text):
        self.bar.setValue(pct)
        if text:
            self.status.setText(f"{text}  {pct}%")

    def _on_error(self, msg):
        self.kill_btn.setVisible(False)
        self.launch_btn.setEnabled(True)
        self.launch_btn.setText("启动游戏")
        self.bar.setValue(0)
        self.status.setText("启动失败：" + msg.splitlines()[0][:80])
        self.append_log("[错误] " + msg)

    def _on_exit(self, code):
        if code not in (0, None):
            try:
                from core import crash
                from .dialogs import CrashDialog
                self.append_log("[崩溃] 游戏异常退出，正在分析日志…")
                CrashDialog(self.win, crash.summarize()).exec()
            except Exception as e:  # noqa: BLE001
                self.append_log(f"[崩溃] 分析失败：{e}")
        self.kill_btn.setVisible(False)
        self.launch_btn.setEnabled(True)
        self.launch_btn.setText("启动游戏")
        self.status.setText(f"游戏已退出（代码 {code}）")
        self.bar.setValue(0)
        self.append_log(f"游戏进程结束，退出代码 {code}")


# ---------------------------------------------------------------- 版本下载页
class DownloadPage(QWidget):
    TABS = [("release", "正式版"), ("snapshot", "快照"),
            ("old", "远古版本"), ("fabric", "Fabric")]

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.mode = "release"
        self.rows = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)

        head = QHBoxLayout()
        head.setSpacing(10)
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title_box.addWidget(label("版本下载", "H1"))
        self.sub_label = label("内置 Mojang 官方源与镜像加速，Java 运行时自动匹配", "Muted")
        title_box.addWidget(self.sub_label)
        head.addLayout(title_box)
        head.addStretch(1)
        self.search = QLineEdit()
        self.search.setPlaceholderText("搜索版本号，例如 1.20.1")
        self.search.setFixedWidth(200)
        self.search.textChanged.connect(self._on_search)
        head.addWidget(self.search)
        dir_btn = icon_button("folder", PRIMARY_DARK, 16, "已有文件夹", "Ghost",
                              "添加已有的 .minecraft 文件夹（同 PCL）")
        dir_btn.clicked.connect(self.add_existing_dir)
        head.addWidget(dir_btn)
        refresh_btn = icon_button("download", PRIMARY_DARK, 16, "刷新列表", "Ghost")
        refresh_btn.clicked.connect(self.reload)
        head.addWidget(refresh_btn)
        lay.addLayout(head)

        tabs = Card(shadow=False, radius=10, fill="#F3F5F8", border=None)
        tabs.setFixedHeight(40)
        tl = QHBoxLayout(tabs)
        tl.setContentsMargins(4, 4, 4, 4)
        tl.setSpacing(4)
        self.tab_buttons = {}
        for key, text in self.TABS:
            b = QPushButton(text)
            b.setObjectName("Tab")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.set_mode(k))
            tl.addWidget(b)
            self.tab_buttons[key] = b
        tl.addStretch(1)
        self.count_label = label("", "MutedSm")
        tl.addWidget(self.count_label)
        self.tab_buttons["release"].setChecked(True)
        lay.addWidget(tabs)

        card = Card()
        cv = QVBoxLayout(card)
        cv.setContentsMargins(8, 8, 8, 8)
        cv.setSpacing(0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.container = QWidget()
        self.list_layout = QVBoxLayout(self.container)
        self.list_layout.setContentsMargins(8, 8, 8, 8)
        self.list_layout.setSpacing(6)
        self.list_layout.addStretch(1)
        self.scroll.setWidget(self.container)
        cv.addWidget(self.scroll)
        lay.addWidget(card, 1)

        self.panel = ProgressPanel("安装进度")
        self.panel._win = self.win
        lay.addWidget(self.panel)

        self._installing = False
        self.rebuild()
        QTimer.singleShot(300, self.reload)

    def add_existing_dir(self):
        from .gamedir_dialog import pick_game_dir
        path = pick_game_dir(self.win)
        if not path:
            return
        try:
            self.win.refresh_all()
        except Exception:
            pass
        self.reload()
        self.sub_label.setText(f"当前目录：{path}")

    def set_mode(self, key):
        self.mode = key
        for k, b in self.tab_buttons.items():
            b.setChecked(k == key)
        self.rebuild()

    def _on_search(self, text):
        self.rebuild()

    def reload(self):
        if self.win.manifest:
            self.rebuild()
        self.win.ensure_manifest(self._on_manifest)

    def _on_manifest(self, data):
        if data:
            self.rebuild()

    def _clear(self):
        while self.list_layout.count() > 1:
            item = self.list_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        self.rows = []

    def rebuild(self):
        manifest = self.win.manifest
        self._clear()
        if not manifest:
            hint = label("正在获取版本列表…", "Muted")
            hint.setAlignment(Qt.AlignCenter)
            hint.setMinimumHeight(160)
            self.list_layout.insertWidget(0, hint)
            return
        versions = manifest.get("versions", [])
        query = self.search.text().strip().lower()
        items = []
        for v in versions:
            t = v.get("type")
            if self.mode == "release":
                if t != "release":
                    continue
            elif self.mode == "snapshot":
                if t != "snapshot":
                    continue
            elif self.mode == "old":
                if t not in ("old_beta", "old_alpha"):
                    continue
            else:  # fabric 只显示正式版
                if t != "release":
                    continue
            if query and query not in v["id"].lower():
                continue
            items.append(v)
        self.count_label.setText(f"共 {len(items)} 个版本")
        for v in items[:250]:
            self.list_layout.insertWidget(self.list_layout.count() - 1, self._row(v))

    def _row(self, v):
        row = Card(soft=True, shadow=False, radius=14)
        row.setFixedHeight(58)
        h = QHBoxLayout(row)
        h.setContentsMargins(14, 8, 10, 8)
        h.setSpacing(10)

        texts = QVBoxLayout()
        texts.setSpacing(1)
        name = QLabel(v["id"])
        name.setStyleSheet("font-size:13.5px; font-weight:700;")
        sub = QLabel(f"{(v.get('releaseTime') or '')[:10]}")
        sub.setObjectName("MutedSm")
        texts.addWidget(name)
        texts.addWidget(sub)
        h.addLayout(texts)
        h.addStretch(1)
        if v.get("type") == "release":
            h.addWidget(Badge("正式版", "pink"))
        elif v.get("type") == "snapshot":
            h.addWidget(Badge("快照", "gray"))
        else:
            h.addWidget(Badge("远古", "gray"))
        h.addSpacing(4)

        if self.mode == "fabric":
            fab = QPushButton("安装 Fabric")
            fab.setObjectName("Ghost")
            fab.setCursor(Qt.PointingHandCursor)
            fab.setFixedHeight(32)
            fab.clicked.connect(lambda _=False, vv=v, b=fab: self.install_fabric(vv["id"], b))
            h.addWidget(fab)

        btn = QPushButton("安装")
        btn.setObjectName("Primary")
        btn.setCursor(Qt.PointingHandCursor)
        btn.setFixedHeight(32)
        btn.setFixedWidth(76)
        if install.is_installed(v["id"]):
            btn.setText("已安装")
            btn.setEnabled(False)
            btn.setObjectName("Ghost")
            btn.setStyleSheet("")
        else:
            btn.clicked.connect(lambda _=False, vv=v, b=btn: self.install_version(vv["id"], b))
        h.addWidget(btn)
        return row

    def _busy(self):
        if self._installing:
            return False
        self._installing = True
        return True

    def install_version(self, vid, btn):
        if not self._busy():
            return
        btn.setEnabled(False)
        btn.setText("安装中")
        self.panel.begin(f"正在安装 {vid}")
        use_mirror = bool(cfg.get("use_mirror", True))

        def work(sig):
            log = log_to(sig)
            prog = progress_to(sig)
            return install.install_version(vid, on_progress=prog, on_log=log,
                                           use_mirror=use_mirror)

        job = run_job(work)
        job.signals.log.connect(self.win.home.append_log)
        job.signals.progress.connect(self.panel.update_progress)
        job.signals.done.connect(lambda res: self._install_done(vid, btn))
        job.signals.error.connect(lambda msg: self._install_failed(btn, msg))

    def install_fabric(self, mc_version, btn):
        if not self._busy():
            return
        btn.setEnabled(False)
        btn.setText("准备中")
        self.panel.begin(f"正在安装 Fabric {mc_version}")
        use_mirror = bool(cfg.get("use_mirror", True))

        def work(sig):
            log = log_to(sig)
            prog = progress_to(sig)
            log(f"获取 Fabric 加载器列表（{mc_version}）…")
            profile = meta.fabric_profile(mc_version)
            fid = profile.get("id") or f"fabric-loader-{mc_version}"
            log(f"使用 {fid}")
            return install.install_version(fid, on_progress=prog, on_log=log,
                                           use_mirror=use_mirror, vj=profile)

        job = run_job(work)
        job.signals.log.connect(self.win.home.append_log)
        job.signals.progress.connect(self.panel.update_progress)
        job.signals.done.connect(lambda res: self._fabric_done(res, btn))
        job.signals.error.connect(lambda msg: self._install_failed(btn, msg))

    def _install_done(self, vid, btn):
        self._installing = False
        self.panel.finish("安装完成")
        btn.setText("已安装")
        btn.setEnabled(False)
        self.win.home.refresh()
        self.rebuild()

    def _fabric_done(self, res, btn):
        self._installing = False
        self.panel.finish("安装完成")
        btn.setText("已安装")
        btn.setEnabled(False)
        self.win.home.refresh()
        self.rebuild()

    def _install_failed(self, btn, msg):
        self._installing = False
        btn.setEnabled(True)
        btn.setText("重试")
        self.panel.title.setText("安装失败")
        self.panel.detail.setText(msg.splitlines()[0][:90])
        self.win.home.append_log("[安装失败] " + msg)


# ---------------------------------------------------------------- 模组页
class ModsPage(QWidget):
    """Modrinth 下载器，project_type 决定下载到 mods / resourcepacks / shaderpacks。"""

    TITLES = {
        "mod": ("模组下载", "数据来自 Modrinth，自动匹配游戏版本与加载器"),
        "resourcepack": ("资源包下载", "数据来自 Modrinth，按游戏版本筛选，一键装进实例"),
        "shader": ("光影下载", "数据来自 Modrinth，装进 shaderpacks（需要 Iris 或 OptiFine）"),
        "datapack": ("数据包下载", "数据来自 Modrinth，装进 datapacks"),
    }

    def __init__(self, win, project_type="mod", embedded=False, on_installed=None,
                 auto_popular=True):
        super().__init__()
        self.win = win
        self.project_type = project_type
        self.embedded = embedded
        self.on_installed = on_installed
        self.auto_popular = auto_popular
        self._started = False
        self.cards = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)

        if not embedded:
            head = QHBoxLayout()
            head.setSpacing(10)
            title_box = QVBoxLayout()
            title_box.setSpacing(2)
            t, d = self.TITLES.get(project_type, self.TITLES["mod"])
            title_box.addWidget(label(t, "H1"))
            title_box.addWidget(label(d, "Muted"))
            head.addLayout(title_box)
            head.addStretch(1)
            lay.addLayout(head)

        filters = Card()
        fl = QHBoxLayout(filters)
        fl.setContentsMargins(14, 12, 14, 12)
        fl.setSpacing(10)
        self.mc_combo = QComboBox()
        self.mc_combo.setFixedWidth(130)
        self.loader_combo = QComboBox()
        self.loader_combo.addItems(["Fabric", "原版"])
        self.loader_combo.setFixedWidth(110)
        placeholders = {
            "mod": "搜索模组，例如 sodium / 机械动力",
            "resourcepack": "搜索资源包，例如 Faithful / 原版增强",
            "shader": "搜索光影，例如 Complementary / BSL",
            "datapack": "搜索数据包",
        }
        self.search = QLineEdit()
        self.search.setPlaceholderText(placeholders.get(project_type, placeholders["mod"]))
        self.search.returnPressed.connect(self.do_search)
        self.search_btn = QPushButton("搜索")
        self.search_btn.setObjectName("Primary")
        self.search_btn.setCursor(Qt.PointingHandCursor)
        self.search_btn.clicked.connect(self.do_search)
        fl.addWidget(label("版本", "Muted"))
        fl.addWidget(self.mc_combo)
        self.loader_label = label("加载器", "Muted")
        if project_type == "mod":
            fl.addWidget(self.loader_label)
            fl.addWidget(self.loader_combo)
        else:
            self.loader_label.hide()
            self.loader_combo.hide()
        fl.addWidget(self.search, 1)
        self.sort_combo = QComboBox()
        self.sort_combo.addItems(["热度优先", "最近更新", "相关度"])
        self.sort_combo.setFixedWidth(104)
        fl.addWidget(self.sort_combo)
        fl.addWidget(self.search_btn)
        lay.addWidget(filters)

        card = Card()
        cv = QVBoxLayout(card)
        cv.setContentsMargins(8, 8, 8, 8)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.container = QWidget()
        self.grid = QGridLayout(self.container)
        self.grid.setContentsMargins(8, 8, 8, 8)
        self.grid.setSpacing(10)
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(1, 1)
        self.scroll.setWidget(self.container)
        cv.addWidget(self.scroll)
        lay.addWidget(card, 1)

        self.status = label("输入关键词开始搜索", "MutedSm")
        lay.addWidget(self.status)

        self._loaded_versions = False
        QTimer.singleShot(500, self._fill_versions)

    def _fill_versions(self):
        if not self.win.manifest:
            self.win.ensure_manifest(lambda _: self._fill_versions())
            return
        self.mc_combo.clear()
        releases = [v["id"] for v in self.win.manifest.get("versions", [])
                    if v.get("type") == "release"]
        self.mc_combo.addItems(releases[:80])
        try:
            from core import instances
            from core.config import cfg as _cfg
            cur = (instances.current() or {}).get("version") or _cfg.get("last_version") or ""
            if cur and self.mc_combo.findText(cur) >= 0:
                self.mc_combo.setCurrentText(cur)
        except Exception:
            pass
        self._loaded_versions = True
        if self.auto_popular and not self._started:
            self._started = True
            QTimer.singleShot(120, self.do_search)

    def current_target(self):
        mc = self.mc_combo.currentText()
        if self.project_type != "mod":
            return mc, ""
        loader = "fabric" if self.loader_combo.currentText() == "Fabric" else ""
        return mc, loader

    def do_search(self):
        if not self._loaded_versions:
            self.status.setText("版本列表还在加载，请稍等…")
            return
        mc, loader = self.current_target()
        query = self.search.text().strip()
        sort_key = {"热度优先": "downloads", "最近更新": "updated",
                    "相关度": "relevance"}.get(self.sort_combo.currentText(), "downloads")
        kind_word = {"mod": "模组", "resourcepack": "资源包", "shader": "光影",
                     "datapack": "数据包"}.get(self.project_type, "内容")
        if not query:
            self.status.setText(f"正在加载热门{kind_word}…（{mc or '全部版本'}）")
        else:
            self.status.setText(f"搜索中…（{mc or '全部版本'}）")
        self.search_btn.setEnabled(False)
        self._clear()

        ptype = self.project_type

        def work(sig):
            return mods_api.search(query, mc, loader, limit=18, project_type=ptype,
                                   sort=sort_key)

        job = run_job(work)
        job.signals.done.connect(self._on_results)
        job.signals.error.connect(self._on_error)

    def _clear(self):
        while self.grid.count():
            item = self.grid.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        self.cards = []

    def _on_results(self, data):
        self.search_btn.setEnabled(True)
        hits = data.get("hits", [])
        noun = {"mod": "个模组", "resourcepack": "个资源包",
                "shader": "个光影", "datapack": "个数据包"}.get(self.project_type, "个结果")
        self.status.setText(f"共找到 {data.get('total', len(hits))} {noun}，显示前 {len(hits)} 个")
        if not hits:
            empty = label("没有找到匹配的内容，换个关键词或版本试试", "Muted")
            empty.setAlignment(Qt.AlignCenter)
            empty.setMinimumHeight(200)
            self.grid.addWidget(empty, 0, 0, 1, 2)
            return
        for i, hit in enumerate(hits):
            card = self._mod_card(hit)
            self.grid.addWidget(card, i // 2, i % 2)
            self.cards.append(card)
        self.grid.setRowStretch(len(hits) // 2 + 1, 1)

    def _on_error(self, msg):
        self.search_btn.setEnabled(True)
        self.status.setText("搜索失败：" + msg.splitlines()[0][:80])

    def _mod_card(self, hit):
        card = Card(soft=True, shadow=False, radius=14)
        card.setFixedHeight(146)
        card.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        v = QVBoxLayout(card)
        v.setContentsMargins(14, 12, 14, 12)
        v.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(10)
        icon = QLabel()
        icon.setFixedSize(44, 44)
        icon.setStyleSheet(
            f"background:{PRIMARY_SOFT}; border-radius:11px; color:{PRIMARY_DARK};"
            "font-weight:700; font-size:16px;"
        )
        icon.setAlignment(Qt.AlignCenter)
        icon.setText((hit.get("title") or "?")[:1].upper())
        if hit.get("icon"):
            self._load_icon(icon, hit["icon"])
        top.addWidget(icon)

        mid = QVBoxLayout()
        mid.setSpacing(1)
        raw_title = (hit.get("title") or "").strip()
        if len(raw_title) > 26:
            raw_title = raw_title[:26].rstrip() + "…"
        title = QLabel(raw_title)
        title.setStyleSheet("font-size:13.5px; font-weight:700;")
        author = QLabel(f"by {hit.get('author') or '未知'}")
        author.setObjectName("MutedSm")
        mid.addWidget(title)
        mid.addWidget(author)
        top.addLayout(mid)
        top.addStretch(1)
        dl = QLabel(self._fmt_downloads(hit.get("downloads", 0)))
        dl.setObjectName("MutedSm")
        top.addWidget(dl)
        v.addLayout(top)

        raw = (hit.get("description") or "").strip()
        if len(raw) > 78:
            raw = raw[:78].rstrip() + "…"
        desc = QLabel(raw)
        desc._raw_en = (hit.get("description") or "").strip()
        desc.setObjectName("Muted")
        desc.setWordWrap(True)
        desc.setFixedHeight(34)
        desc.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        v.addWidget(desc)

        bottom = QHBoxLayout()
        bottom.setSpacing(6)
        cats = hit.get("categories") or []
        for c in cats[:3]:
            bottom.addWidget(Badge(c, "gray"))
        bottom.addStretch(1)
        trans_btn = QPushButton("译")
        trans_btn.setObjectName("Ghost")
        trans_btn.setCursor(Qt.PointingHandCursor)
        trans_btn.setFixedHeight(28)
        trans_btn.setFixedWidth(34)
        trans_btn.setToolTip("把这段英文简介翻译成中文（内置 AI）")
        trans_btn.clicked.connect(lambda _=False, d=desc, b=trans_btn: self.ai_translate(d, b))
        bottom.addWidget(trans_btn)
        detail_btn = QPushButton("详情")
        detail_btn.setObjectName("Ghost")
        detail_btn.setCursor(Qt.PointingHandCursor)
        detail_btn.setFixedHeight(28)
        detail_btn.setFixedWidth(50)
        detail_btn.clicked.connect(lambda _=False, h=hit: self.open_detail(h))
        bottom.addWidget(detail_btn)
        btn = QPushButton("安装")
        btn.setObjectName("Primary")
        btn.setCursor(Qt.PointingHandCursor)
        btn.setFixedHeight(28)
        btn.setFixedWidth(64)
        btn.clicked.connect(lambda _=False, h=hit, b=btn: self.install(h, b))
        bottom.addWidget(btn)
        v.addLayout(bottom)

        # 双击卡片也能进详情
        card.mouseDoubleClickEvent = lambda e, h=hit: self.open_detail(h)
        return card

    def ai_translate(self, desc_label, btn):
        """单个模组的英文简介 → 中文，点一次翻一次。"""
        from core import ai
        from .workers import run_job

        text = getattr(desc_label, "_raw_en", "") or desc_label.text()
        if getattr(desc_label, "_translated", None):
            desc_label.setText(desc_label._translated)
            return
        if not text:
            return
        btn.setEnabled(False)
        btn.setText("…")

        def work(sig):
            return ai.translate(text)

        job = run_job(work)

        def done(res):
            btn.setEnabled(True)
            btn.setText("译")
            if res.get("ok"):
                zh = (res.get("text") or "").strip()
                if len(zh) > 78:
                    zh = zh[:78].rstrip() + "…"
                desc_label._translated = zh
                desc_label.setText(zh)
                self.status.setText("已翻译（再点一下恢复英文）")
            else:
                self.status.setText("翻译失败：" + str(res.get("error"))[:60])

        job.signals.done.connect(done)  # noqa: SLF001
        job.signals.error.connect(lambda m: done({"ok": False, "error": m}))

    def open_detail(self, hit):
        from .detail_dialog import ProjectDetailDialog
        mc, loader = self.current_target()
        dlg = ProjectDetailDialog(self.win, hit, self.project_type, mc, loader,
                                  on_installed=self._after_detail_install)
        dlg.exec()

    def _after_detail_install(self):
        if self.on_installed:
            try:
                self.on_installed()
            except Exception:
                pass

    def _fmt_downloads(self, n):
        try:
            n = int(n)
        except Exception:
            return ""
        if n >= 1_000_000:
            return f"{n / 1_000_000:.1f}M 下载"
        if n >= 1_000:
            return f"{n / 1_000:.0f}K 下载"
        return f"{n} 下载"

    def _load_icon(self, widget, url):
        def work(sig):
            return mods_api.fetch_icon(url)

        job = run_job(work)

        def apply(data):
            if not data:
                return
            pm = QPixmap()
            if pm.loadFromData(data):
                pm = pm.scaled(44, 44, Qt.KeepAspectRatioByExpanding,
                               Qt.SmoothTransformation)
                widget.setText("")
                widget.setPixmap(pm)

        job.signals.done.connect(apply)

    def install(self, hit, btn):
        mc, loader = self.current_target()
        ptype = self.project_type
        btn.setEnabled(False)
        btn.setText("…")
        self.status.setText(f"正在安装 {hit.get('title')}…")
        toast_key = f"mod-{hit.get('id')}"
        try:
            self.win.progress_toast(toast_key, hit.get("title") or "下载中", "下载中…")
        except Exception:
            toast_key = ""

        def work(sig):
            log = log_to(sig)
            return mods_api.install_mod(hit.get("id"), mc, loader,
                                        mods_dir=None, on_log=log, project_type=ptype)

        job = run_job(work)

        def done(path):
            btn.setText("已安装")
            self.status.setText(f"已保存到 {path}")
            try:
                if toast_key:
                    self.win.finish_progress(
                        toast_key, f"已保存 {Path(str(path)).name}"[:60], seconds=4)
                else:
                    self.win.show_toast("下载完成", Path(str(path)).name[:60])
            except Exception:
                pass
            if self.on_installed:
                try:
                    self.on_installed()
                except Exception:
                    pass

        def failed(msg):
            btn.setEnabled(True)
            btn.setText("重试")
            self.status.setText("安装失败：" + msg.splitlines()[0][:80])
            try:
                if toast_key:
                    self.win.finish_progress(toast_key, "下载失败", seconds=4)
            except Exception:
                pass

        job.signals.done.connect(done)
        job.signals.error.connect(failed)


# ---------------------------------------------------------------- Java 页
class JavaPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)

        head = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title_box.addWidget(label("Java 运行时", "H1"))
        title_box.addWidget(label("自动检测本机 Java，缺失时一键下载 Temurin JRE", "Muted"))
        head.addLayout(title_box)
        head.addStretch(1)
        rescan = QPushButton("重新检测")
        rescan.setObjectName("Ghost")
        rescan.setCursor(Qt.PointingHandCursor)
        rescan.clicked.connect(self.refresh)
        head.addWidget(rescan)
        lay.addLayout(head)

        card = Card()
        self.list_layout = QVBoxLayout(card)
        self.list_layout.setContentsMargins(18, 16, 18, 18)
        self.list_layout.setSpacing(10)
        self.list_layout.addWidget(label("已检测到的 Java", "H2"))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        self.items_container = QVBoxLayout(inner)
        self.items_container.setContentsMargins(0, 0, 6, 0)
        self.items_container.setSpacing(8)
        self.items_container.addStretch(1)
        scroll.setWidget(inner)
        self.list_layout.addWidget(scroll, 1)
        self.empty_label = label("没有检测到 Java，可用下方按钮自动下载", "Muted")
        self.list_layout.addWidget(self.empty_label)
        lay.addWidget(card, 1)

        dl = Card()
        dv = QVBoxLayout(dl)
        dv.setContentsMargins(18, 16, 18, 18)
        dv.setSpacing(12)
        dv.addWidget(label("自动下载 Java", "H2"))
        dv.addWidget(label("Minecraft 1.20.5+ 需要 Java 21，1.18~1.20.4 需要 Java 17，"
                           "1.16 及更早多为 Java 8。", "Muted"))
        row = QHBoxLayout()
        row.setSpacing(10)
        for major in (8, 17, 21):
            b = QPushButton(f"下载 Java {major}")
            b.setObjectName("Ghost")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, m=major, bb=b: self.download(m, bb))
            row.addWidget(b)
        row.addStretch(1)
        dv.addLayout(row)
        self.panel = ProgressPanel("下载进度")
        dv.addWidget(self.panel)
        lay.addWidget(dl)

        self._rows = []
        self.refresh()

    def refresh(self):
        while self.items_container.count():
            item = self.items_container.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
                w.deleteLater()
        self.items_container.addStretch(1)
        self._rows = []
        javas = java_api.detect_javas(refresh=True)
        self.empty_label.setVisible(not javas)
        for info in javas:
            self._rows.append(self._java_row(info))

    def _java_row(self, info):
        row = Card(soft=True, shadow=False, radius=12)
        row.setFixedHeight(56)
        h = QHBoxLayout(row)
        h.setContentsMargins(14, 10, 12, 10)
        h.setSpacing(12)
        h.addWidget(Badge(f"Java {info['major']}", "pink"))
        box = QVBoxLayout()
        box.setSpacing(1)
        ver = QLabel(info.get("version") or "")
        ver.setStyleSheet("font-size:12.5px; font-weight:600;")
        ver.setMaximumWidth(520)
        path = QLabel(info.get("exe") or "")
        path.setObjectName("MutedSm")
        path.setMaximumWidth(520)
        box.addWidget(ver)
        box.addWidget(path)
        h.addLayout(box, 1)
        use = QPushButton("使用")
        use.setObjectName("Ghost")
        use.setCursor(Qt.PointingHandCursor)
        use.setFixedHeight(30)

        def pick():
            cfg["java_path"] = info["exe"]
            cfg.save()
            use.setText("已选用")
            use.setEnabled(False)

        use.clicked.connect(pick)
        is_current = cfg.get("java_path") == info["exe"]
        if is_current:
            use.setText("已选用")
            use.setEnabled(False)
        h.addWidget(use)
        self.items_container.insertWidget(self.items_container.count() - 1, row)
        return row

    def download(self, major, btn):
        btn.setEnabled(False)
        self.panel.begin(f"正在下载 Java {major}")

        def work(sig):
            log = log_to(sig)
            prog = progress_to(sig)
            return java_api.download_java(major, on_progress=prog, on_log=log)

        job = run_job(work)
        job.signals.log.connect(self.win.home.append_log)
        job.signals.progress.connect(self.panel.update_progress)
        job.signals.done.connect(lambda exe: self._done(exe, btn))
        job.signals.error.connect(lambda msg: self._failed(msg, btn))

    def _done(self, exe, btn):
        btn.setEnabled(True)
        self.panel.finish("完成")
        cfg["java_path"] = exe
        cfg.save()
        self.refresh()
        self.win.home.refresh()

    def _failed(self, msg, btn):
        btn.setEnabled(True)
        self.panel.title.setText("下载失败")
        self.panel.detail.setText(msg.splitlines()[0][:90])


# ---------------------------------------------------------------- 设置页
class SettingsPage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(0, 0, 6, 0)
        lay.setSpacing(14)
        scroll.setWidget(inner)
        outer.addWidget(scroll)

        lay.addWidget(label("设置", "H1"))
        lay.addWidget(label("玩家信息、内存与下载源", "Muted"))

        card = Card()
        v = QVBoxLayout(card)
        v.setContentsMargins(20, 18, 20, 20)
        v.setSpacing(16)
        v.addWidget(label("玩家信息", "H2"))

        r1 = QHBoxLayout()
        r1.addWidget(label("玩家名", "Muted"))
        r1.addStretch(1)
        self.username = QLineEdit()
        self.username.setFixedWidth(240)
        self.username.setPlaceholderText("离线模式下的游戏 ID")
        r1.addWidget(self.username)
        v.addLayout(r1)
        v.addWidget(HLine())

        v.addWidget(label("内存分配", "H2"))
        mem_row = QHBoxLayout()
        self.mem_slider = QSlider(Qt.Horizontal)
        self.mem_slider.setRange(1024, 32768)
        self.mem_slider.setSingleStep(512)
        self.mem_slider.setPageStep(1024)
        self.mem_label = label("4 GB", "BigNumber")
        mem_row.addWidget(self.mem_slider, 1)
        mem_row.addSpacing(12)
        mem_row.addWidget(self.mem_label)
        v.addLayout(mem_row)
        v.addWidget(label("建议分配 4~8 GB，数值越大启动越吃内存", "MutedSm"))
        v.addWidget(HLine())

        v.addWidget(label("下载与目录", "H2"))
        r2 = QHBoxLayout()
        r2.addWidget(label("下载源", "Muted"))
        r2.addStretch(1)
        self.source = QComboBox()
        self.source.addItem("镜像加速（推荐国内）", True)
        self.source.addItem("Mojang 官方源", False)
        self.source.setFixedWidth(220)
        r2.addWidget(self.source)
        v.addLayout(r2)

        r3 = QHBoxLayout()
        r3.addWidget(label("游戏目录", "Muted"))
        self.gamedir = QLineEdit()
        r3.addWidget(self.gamedir, 1)
        browse = QPushButton("浏览")
        browse.setObjectName("Ghost")
        browse.setCursor(Qt.PointingHandCursor)
        browse.clicked.connect(self.browse_dir)
        r3.addWidget(browse)
        v.addLayout(r3)

        r4 = QHBoxLayout()
        r4.addWidget(label("微软客户端 ID", "Muted"))
        self.ms_cid = QLineEdit()
        self.ms_cid.setPlaceholderText("留空即用内置公共客户端（推荐，免注册）")
        r4.addWidget(self.ms_cid, 1)
        v.addLayout(r4)
        v.addWidget(label("一般不用填：留空就是内置公共客户端，登录时不输任何东西。"
                          "想用自己的 Azure 应用时才需要填（应用注册 → 仅个人 Microsoft 账户）。", "MutedSm"))
        lay.addWidget(card)

        theme_card = Card()
        tv = QVBoxLayout(theme_card)
        tv.setContentsMargins(20, 18, 20, 20)
        tv.setSpacing(12)
        tv.addWidget(label("主题配色", "H2"))
        tv.addWidget(label("点一下立即生效，会写进配置，下次启动沿用。", "MutedSm"))
        trow = QHBoxLayout()
        trow.setSpacing(10)
        self.theme_btns = []
        for key, text in theme_names():
            b = QPushButton(text)
            b.setCursor(Qt.PointingHandCursor)
            b.setMinimumHeight(34)
            b.clicked.connect(lambda _=False, k=key: self.apply_theme(k))
            trow.addWidget(b)
            self.theme_btns.append((key, b))
        trow.addStretch(1)
        tv.addLayout(trow)
        lay.addWidget(theme_card)

        fx_card = Card()
        fv = QVBoxLayout(fx_card)
        fv.setContentsMargins(20, 18, 20, 20)
        fv.setSpacing(10)
        fv.addWidget(label("灵动视效", "H2"))
        fv.addWidget(label("液态玻璃质感：半透明面板、渐变高光、切页淡入。点开关立即生效。", "MutedSm"))
        frow = QHBoxLayout()
        self.glass_btn = QPushButton()
        self.glass_btn.setCursor(Qt.PointingHandCursor)
        self.glass_btn.setCheckable(True)
        self.glass_btn.setChecked(bool(getattr(_theme, "GLASS", False)))
        self.glass_btn.setFixedHeight(34)
        self.glass_btn.setMinimumWidth(96)
        self.glass_btn.clicked.connect(self.toggle_glass)
        frow.addWidget(self.glass_btn)
        frow.addStretch(1)
        fv.addLayout(frow)
        lay.addWidget(fx_card)
        self._sync_glass_btn()

        lay.addWidget(self._music_card())
        lay.addWidget(self._server_card())

        about_card = Card()
        av = QVBoxLayout(about_card)
        av.setContentsMargins(20, 18, 20, 20)
        av.setSpacing(10)
        av.addWidget(label("关于 / 官网", "H2"))
        av.addWidget(label(f"JiaMCL v{VERSION} · 不分发任何 Minecraft 游戏文件", "MutedSm"))
        arow = QHBoxLayout()
        arow.setSpacing(10)
        site = QPushButton("  访问 JiaMCL 官网")
        site.setObjectName("Primary")
        site.setIcon(make_icon("globe", "#FFFFFF", 16))
        site.setCursor(Qt.PointingHandCursor)
        site.setMinimumHeight(36)
        site.setFixedWidth(190)
        site.clicked.connect(self.open_website)
        arow.addWidget(site)
        aurl = label("http://m.jiamc.cc:35164", "MutedSm")
        aurl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        arow.addWidget(aurl)
        arow.addStretch(1)
        av.addLayout(arow)
        lay.addWidget(about_card)

        foot = QHBoxLayout()
        self.tip = label("", "MutedSm")
        foot.addWidget(self.tip)
        foot.addStretch(1)
        save = QPushButton("保存设置")
        save.setObjectName("Primary")
        save.setCursor(Qt.PointingHandCursor)
        save.setFixedWidth(120)
        save.clicked.connect(self.save)
        foot.addWidget(save)
        lay.addLayout(foot)
        lay.addStretch(1)

        self.load_values()

    def _server_card(self):
        from core import account as _acc
        card = Card()
        sv = QVBoxLayout(card)
        sv.setContentsMargins(20, 18, 20, 20)
        sv.setSpacing(12)
        sv.addWidget(label("服务器与服务", "H2"))
        sv.addWidget(label(
            "已内置官方服务器地址，一般不用改。启动时自动检查更新并提示，"
            "账号登录也走这个地址。", "MutedSm", wrap=True))

        r = QHBoxLayout()
        r.addWidget(label("服务器地址", "Muted"))
        self.server_base = QLineEdit()
        self.server_base.setPlaceholderText(DEFAULT_SERVER_BASE)
        r.addWidget(self.server_base, 1)
        sv.addLayout(r)

        br = QHBoxLayout()
        br.setSpacing(10)
        chk = QPushButton("  检查更新")
        chk.setObjectName("Ghost")
        chk.setIcon(make_icon("refresh", PRIMARY_DARK, 15))
        chk.setCursor(Qt.PointingHandCursor)
        chk.setMinimumHeight(34)
        chk.clicked.connect(self.check_update_now)
        br.addWidget(chk)
        acc_btn = QPushButton("  账号登录")
        acc_btn.setObjectName("Ghost")
        acc_btn.setIcon(make_icon("user", PRIMARY_DARK, 15))
        acc_btn.setCursor(Qt.PointingHandCursor)
        acc_btn.setMinimumHeight(34)
        acc_btn.clicked.connect(self.open_account)
        br.addWidget(acc_btn)
        br.addStretch(1)
        sv.addLayout(br)

        self.server_state = label(
            (f"已登录：{_acc.current().get('username')}" if _acc.is_logged_in()
             else "未登录 JiaMC 账号"), "MutedSm")
        sv.addWidget(self.server_state)
        return card

    def check_update_now(self):
        base = self.server_base.text().strip().rstrip("/") or DEFAULT_SERVER_BASE
        if base != (cfg.get("server_base") or ""):
            cfg["server_base"] = base
            cfg.save()
        self.win.check_update(silent=False)
        self.tip.setText("正在检查更新…")

    def open_account(self):
        from .account_dialog import SiteAccountDialog
        from core import account as _acc
        dlg = SiteAccountDialog(self.win)
        if dlg.exec():
            self.server_state.setText(f"已登录：{_acc.current().get('username')}")
            self.win.refresh_site_account()
            self.win.show_toast("账号登录成功")

    def _music_card(self):
        card = Card()
        mv = QVBoxLayout(card)
        mv.setContentsMargins(20, 18, 20, 20)
        mv.setSpacing(12)
        mv.addWidget(label("本地音乐", "H2"))
        mv.addWidget(label("开启后右下角出现一个圆形按钮：左键暂停 / 继续，右键下一首，可以拖着走。"
                          "支持 mp3 / flac / wav / ogg / m4a / aac / wma。", "MutedSm"))

        row = QHBoxLayout()
        row.addWidget(label("启用播放器", "Muted"))
        row.addStretch(1)
        self.music_chk = QCheckBox("开启")
        self.music_chk.setCursor(Qt.PointingHandCursor)
        row.addWidget(self.music_chk)
        mv.addLayout(row)

        drow = QHBoxLayout()
        drow.addWidget(label("音乐目录", "Muted"))
        self.music_dir = QLineEdit()
        self.music_dir.setPlaceholderText("留空则用默认目录 C:\\" + ROOT_DIR_NAME)
        drow.addWidget(self.music_dir, 1)
        mb = QPushButton("浏览")
        mb.setObjectName("Ghost")
        mb.setCursor(Qt.PointingHandCursor)
        mb.clicked.connect(self.browse_music)
        drow.addWidget(mb)
        ob = QPushButton("打开")
        ob.setObjectName("Ghost")
        ob.setCursor(Qt.PointingHandCursor)
        ob.clicked.connect(self.open_music_dir)
        drow.addWidget(ob)
        rb = QPushButton("恢复默认")
        rb.setObjectName("Ghost")
        rb.setCursor(Qt.PointingHandCursor)
        rb.clicked.connect(self.reset_music_dir)
        drow.addWidget(rb)
        mv.addLayout(drow)
        self.music_hint = label("", "MutedSm")
        mv.addWidget(self.music_hint)

        vrow = QHBoxLayout()
        vrow.addWidget(label("音量", "Muted"))
        self.music_vol = QSlider(Qt.Horizontal)
        self.music_vol.setRange(0, 100)
        self.music_vol.setFixedWidth(220)
        self.music_vol.valueChanged.connect(self._music_volume_changed)
        vrow.addWidget(self.music_vol)
        self.music_vol_label = label("70%", "MutedSm")
        vrow.addWidget(self.music_vol_label)
        vrow.addStretch(1)
        mv.addLayout(vrow)
        return card

    def browse_music(self):
        path = QFileDialog.getExistingDirectory(
            self, "选择音乐文件夹",
            self.music_dir.text().strip() or default_music_dir())
        if path:
            self.music_dir.setText(path)
            self._refresh_music_hint()

    def open_music_dir(self):
        from PySide6.QtGui import QDesktopServices

        folder = self.music_dir.text().strip() or default_music_dir()
        try:
            Path(folder).mkdir(parents=True, exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(folder))
        except Exception as e:  # noqa: BLE001
            self.music_hint.setText(f"打不开：{e}")

    def reset_music_dir(self):
        path = default_music_dir()
        self.music_dir.setText(path)
        self._refresh_music_hint()

    def _refresh_music_hint(self):
        folder = self.music_dir.text().strip() or default_music_dir()
        from .music import scan_tracks

        try:
            n = len(scan_tracks(folder))
        except Exception:
            n = 0
        self.music_hint.setText(
            f"当前目录：{folder}　·　找到 {n} 首"
            + ("" if n else "（把 mp3 拖进去再点保存）"))

    def _music_volume_changed(self, value):
        self.music_vol_label.setText(f"{value}%")
        cfg["music_volume"] = int(value)
        player = getattr(self.win, "music", None)
        if player is not None and getattr(player, "audio", None) is not None:
            try:
                player._volume()
            except Exception:
                pass

    def load_values(self):
        self.username.setText(cfg.get("username") or "Steve")
        mem = int(cfg.get("memory_mb", 4096))
        self.mem_slider.setValue(max(1024, min(mem, 32768)))
        self.mem_label.setText(f"{mem / 1024:.1f} GB" if mem % 1024 else f"{mem // 1024} GB")
        self.mem_slider.valueChanged.connect(
            lambda v: self.mem_label.setText(f"{v / 1024:.1f} GB" if v % 1024 else f"{v // 1024} GB")
        )
        self.source.setCurrentIndex(0 if cfg.get("use_mirror", True) else 1)
        self.gamedir.setText(str(cfg.game_dir))
        self.ms_cid.setText(str(cfg.get("ms_client_id") or ""))
        self.server_base.setText(str(cfg.get("server_base") or ""))
        self.music_chk.setChecked(bool(cfg.get("music_enabled")))
        self.music_dir.setText(str(cfg.get("music_dir") or default_music_dir()))
        self._refresh_music_hint()
        self.music_vol.setValue(int(cfg.get("music_volume", 70) or 0))
        self.music_vol_label.setText(f"{self.music_vol.value()}%")
        self._sync_theme_buttons()

    def _theme_chip_style(self, swatch, checked):
        if checked:
            return (f"QPushButton{{background:{swatch}; color:#FFFFFF; border:none;"
                    "border-radius:9px; padding:7px 16px; font-weight:600;}")
        return ("QPushButton{background:#FFFFFF; color:#4B5563; border:1px solid #E3E8EF;"
                "border-radius:9px; padding:7px 16px; font-weight:600;}"
                f"QPushButton:hover{{border-color:{swatch}; color:{swatch};}}")

    def _sync_theme_buttons(self):
        cur = _theme.current_theme()
        for key, btn in getattr(self, "theme_btns", []):
            swatch = _theme.PALETTES[key]["swatch"]
            btn.setStyleSheet(self._theme_chip_style(swatch, key == cur))

    def toggle_glass(self):
        on = _theme.set_glass(self.glass_btn.isChecked())
        cfg["glass"] = bool(on)
        cfg.save()
        self._sync_glass_btn()
        self.tip.setText("灵动视效已%s" % ("开启" if on else "关闭"))
        QTimer.singleShot(2200, lambda: self.tip.setText(""))

    def _sync_glass_btn(self):
        on = bool(getattr(_theme, "GLASS", False))
        self.glass_btn.setChecked(on)
        self.glass_btn.setText("已开启" if on else "已关闭")
        self.glass_btn.setStyleSheet(
            "QPushButton{background:%s; color:#FFFFFF; border:1px solid #FFFFFF; "
            "border-radius:13px; padding:0 18px; font-size:13px; font-weight:700;}" % PRIMARY
            if on else
            "QPushButton{background:rgba(255,255,255,0.6); color:%s; border:1px solid %s; "
            "border-radius:13px; padding:0 18px; font-size:13px;}" % (MUTED, BORDER))

    def apply_theme(self, key):
        _theme.set_theme(key)
        cfg["theme"] = key
        cfg.save()
        self._sync_theme_buttons()
        self.tip.setText("主题已切换")
        QTimer.singleShot(2200, lambda: self.tip.setText(""))
        if hasattr(self.win, "retheme"):
            self.win.retheme()

    WEBSITE = "http://m.jiamc.cc:35164"

    def open_website(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl(self.WEBSITE))
        self.win.show_toast("已打开官网", self.WEBSITE, seconds=4)

    def browse_dir(self):
        path = QFileDialog.getExistingDirectory(self, "选择游戏目录", str(cfg.game_dir))
        if path:
            self.gamedir.setText(path)

    def save(self):
        cfg["username"] = self.username.text().strip() or "Steve"
        cfg["memory_mb"] = int(self.mem_slider.value())
        cfg["use_mirror"] = bool(self.source.currentData())
        cfg["ms_client_id"] = self.ms_cid.text().strip()
        cfg["theme"] = _theme.current_theme()
        cfg["music_enabled"] = bool(self.music_chk.isChecked())
        cfg["music_dir"] = self.music_dir.text().strip()
        cfg["music_volume"] = int(self.music_vol.value())
        cfg["server_base"] = (self.server_base.text().strip().rstrip("/")
                               or DEFAULT_SERVER_BASE)
        new_dir = self.gamedir.text().strip()
        if new_dir:
            cfg["game_dir"] = new_dir
            try:
                os.makedirs(new_dir, exist_ok=True)
            except Exception:
                pass
        cfg.save()
        if hasattr(self.win, "music_toggle"):
            try:
                self.win.music_toggle(cfg["music_enabled"], cfg["music_dir"])
            except Exception:
                pass
        self.tip.setText("已保存 ✔")
        self.win.home.refresh()
        QTimer.singleShot(2500, lambda: self.tip.setText(""))
"""实例管理页：多实例、切换、复制删除、加载器选择。"""
import os
import shutil

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileDialog,
                               QHBoxLayout, QLabel, QLineEdit, QProgressBar,
                               QPlainTextEdit, QPushButton, QScrollArea,
                               QVBoxLayout, QWidget)

from core.plat import open_path
from core import install, instances, java as java_api, loaders, meta
from core.config import DATA_DIR, cfg
from core.net import human_size

from .theme import (PRIMARY, PRIMARY_DARK, PRIMARY_SOFT, Avatar, Badge, Card,
                    HLine, icon_button, label, make_icon)
from .workers import log_to, progress_to, run_job

LOADER_NAMES = ["原版", "Fabric", "Quilt", "Forge", "NeoForge"]


class ProgressDialog(QDialog):
    """统一的任务进度窗：日志 + 进度条。"""

    def __init__(self, win, title, work_fn, on_done=None):
        super().__init__(win)
        self.setWindowTitle(title)
        self.resize(660, 460)
        self._on_done = on_done
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)
        lay.addWidget(label(title, "H2"))

        self.bar = QProgressBar()
        self.bar.setFixedHeight(8)
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(False)
        lay.addWidget(self.bar)

        self.status = label("准备中…", "MutedSm")
        lay.addWidget(self.status)

        self.log = QPlainTextEdit()
        self.log.setObjectName("Log")
        self.log.setReadOnly(True)
        lay.addWidget(self.log, 1)

        row = QHBoxLayout()
        row.addStretch(1)
        self.close_btn = QPushButton("后台运行")
        self.close_btn.setObjectName("Ghost")
        self.close_btn.clicked.connect(self.reject)
        row.addWidget(self.close_btn)
        lay.addLayout(row)

        self._toast_key = f"progress-{id(self)}"
        try:
            if win is not None:
                win.progress_toast(self._toast_key, title, "准备中…")
        except Exception:
            self._toast_key = ""
        job = run_job(work_fn)
        job.signals.log.connect(self._log)
        job.signals.progress.connect(self._progress)
        job.signals.done.connect(self._done)
        job.signals.error.connect(self._failed)

    def _log(self, text):
        self.log.appendPlainText(text)

    def _progress(self, pct, text=""):
        self.bar.setValue(int(pct))
        if text:
            self.status.setText(text)
        try:
            if self._toast_key and self.win is not None:
                self.win.progress_toast(self._toast_key, self.windowTitle(),
                                        f"{int(pct)}%  {text}".strip())
        except Exception:
            pass

    def _done(self, result):
        self.bar.setValue(100)
        self.status.setText("完成")
        self.close_btn.setText("关闭")
        self._log("✔ 完成")
        try:
            if self._toast_key and self.win is not None:
                self.win.finish_progress(self._toast_key, "已保存到本地", seconds=4)
            elif self.win is not None:
                self.win.show_toast("下载完成", self.windowTitle()[:60], seconds=4)
        except Exception:
            pass
        if self._on_done:
            try:
                self._on_done(result)
            except Exception:
                pass

    def _failed(self, msg):
        self.status.setText("失败：" + msg.splitlines()[0][:60])
        self._log("[失败] " + msg)


class NewInstanceDialog(QDialog):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.setWindowTitle("新建实例")
        self.setFixedWidth(520)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(12)
        lay.addWidget(label("新建实例", "H1"))
        lay.addWidget(label("每个实例有独立的 mods / 存档 / 配置，互不干扰", "Muted"))

        lay.addWidget(label("实例名称", "H3"))
        self.name = QLineEdit()
        self.name.setPlaceholderText("例如：生存 1.21 / 光影建筑")
        lay.addWidget(self.name)

        row = QHBoxLayout()
        row.setSpacing(10)
        col1 = QVBoxLayout()
        col1.setSpacing(4)
        col1.addWidget(label("游戏版本", "H3"))
        self.version = QComboBox()
        self.version.setEditable(True)
        self.version.setMinimumWidth(170)
        col1.addWidget(self.version)
        row.addLayout(col1)
        col2 = QVBoxLayout()
        col2.setSpacing(4)
        col2.addWidget(label("加载器", "H3"))
        self.loader = QComboBox()
        self.loader.addItems(LOADER_NAMES)
        self.loader.currentTextChanged.connect(self._on_loader)
        self.version.currentTextChanged.connect(self._on_loader)
        col2.addWidget(self.loader)
        row.addLayout(col2)
        col3 = QVBoxLayout()
        col3.setSpacing(4)
        col3.addWidget(label("加载器版本", "H3"))
        self.loader_ver = QComboBox()
        col3.addWidget(self.loader_ver)
        row.addLayout(col3)
        lay.addLayout(row)

        self.auto_install = QCheckBox("创建后立即下载游戏文件（含 Java 自动匹配）")
        self.auto_install.setChecked(True)
        lay.addWidget(self.auto_install)

        tip = label("实例会建在 %APPDATA%\\JiaMCL\\instances 下，也可以之后再从「资源」里装 mod。", "MutedSm")
        tip.setWordWrap(True)
        lay.addWidget(tip)

        row2 = QHBoxLayout()
        row2.addStretch(1)
        cancel = QPushButton("取消")
        cancel.setObjectName("Ghost")
        cancel.clicked.connect(self.reject)
        row2.addWidget(cancel)
        ok = QPushButton("创建")
        ok.setObjectName("Primary")
        ok.clicked.connect(self.accept)
        row2.addWidget(ok)
        lay.addLayout(row2)

        self._versions_loaded = False
        QTimer.singleShot(60, self._fill_versions)

    def _fill_versions(self):
        if not self.win.manifest:
            self.win.ensure_manifest(lambda _: self._fill_versions())
            return
        vs = self.win.manifest.get("versions", [])
        self.version.clear()
        for v in vs[:200]:
            self.version.addItem(v["id"], v["id"])
        self._versions_loaded = True

    def _on_loader(self, *_a):
        name = self.loader.currentText()
        self.loader_ver.clear()
        if name == "原版" or not self._versions_loaded:
            return
        mc = self.version.currentText()
        if not mc:
            return

        def work(sig):
            return loaders.versions_for(name, mc)

        job = run_job(work)
        job.signals.done.connect(self._fill_loader_versions)
        job.signals.error.connect(lambda e: self.loader_ver.addItem("获取失败"))

    def _fill_loader_versions(self, vers):
        self.loader_ver.clear()
        self.loader_ver.addItem("最新", "")
        for v in (vers or [])[:30]:
            self.loader_ver.addItem(v, v)

    def result_data(self):
        return {
            "name": self.name.text().strip(),
            "version": self.version.currentText().strip(),
            "loader": self.loader.currentText(),
            "loader_version": self.loader_ver.currentData() or "",
            "install_now": self.auto_install.isChecked(),
        }


class InstancePage(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)

        head = QHBoxLayout()
        head.setSpacing(10)
        box = QVBoxLayout()
        box.setSpacing(2)
        box.addWidget(label("实例", "H1"))
        self.sub = label("每个实例独立 mods / 存档 / 配置", "Muted")
        box.addWidget(self.sub)
        head.addLayout(box)
        head.addStretch(1)
        new_btn = QPushButton("  新建实例")
        new_btn.setObjectName("Primary")
        new_btn.setIcon(make_icon("download", "#FFFFFF", 15))
        new_btn.setCursor(Qt.PointingHandCursor)
        new_btn.clicked.connect(self.new_instance)
        head.addWidget(new_btn)
        lay.addLayout(head)

        card = Card()
        cv = QVBoxLayout(card)
        cv.setContentsMargins(8, 8, 8, 8)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        self.list_box = QVBoxLayout(inner)
        self.list_box.setContentsMargins(8, 8, 8, 8)
        self.list_box.setSpacing(10)
        self.scroll.setWidget(inner)
        cv.addWidget(self.scroll)
        lay.addWidget(card, 1)

        self.refresh()

    # ---------------- 列表 ----------------
    def refresh(self):
        while self.list_box.count():
            item = self.list_box.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

        items = instances.list_all()
        cur = instances.current()
        if not items:
            self.list_box.addWidget(label("还没有实例，点右上角新建一个", "Muted"))
            return
        for it in items:
            self.list_box.addWidget(self._row(it, cur.get("id") == it.get("id")))
        self.list_box.addStretch(1)

    def _row(self, it, is_current):
        card = Card()
        h = QHBoxLayout(card)
        h.setContentsMargins(16, 14, 16, 14)
        h.setSpacing(14)

        icon = QLabel()
        icon.setFixedSize(46, 46)
        icon.setAlignment(Qt.AlignCenter)
        icon.setStyleSheet(f"background:{PRIMARY_SOFT}; border-radius:12px;")
        icon.setPixmap(make_icon("pack", PRIMARY_DARK, 24).pixmap(24, 24))
        custom = it.get("icon") or ""
        if custom and os.path.exists(custom):
            pm = QPixmap(custom)
            if not pm.isNull():
                icon.setPixmap(pm.scaled(40, 40, Qt.KeepAspectRatioByExpanding,
                                         Qt.SmoothTransformation))
        h.addWidget(icon)

        box = QVBoxLayout()
        box.setSpacing(3)
        name_row = QHBoxLayout()
        name_row.setSpacing(8)
        name_row.addWidget(label(it.get("name") or "未命名", "H2"))
        if is_current:
            name_row.addWidget(Badge("当前", "pink"))
        name_row.addStretch(1)
        box.addLayout(name_row)
        loader = it.get("loader") or "原版"
        meta_text = f"{it.get('version') or '未选择版本'} · {loader}"
        if it.get("loader_version"):
            meta_text += f" {it['loader_version']}"
        box.addWidget(label(meta_text, "MutedSm"))
        if it.get("note"):
            note = label(it["note"], "MutedSm")
            note.setWordWrap(True)
            box.addWidget(note)
        path_label = label(it.get("dir") or "", "MutedSm")
        path_label.setWordWrap(True)
        box.addWidget(path_label)
        h.addLayout(box, 1)

        use = QPushButton("使用中" if is_current else "切换")
        use.setObjectName("Ghost")
        use.setEnabled(not is_current)
        use.setCursor(Qt.PointingHandCursor)
        use.clicked.connect(lambda _=False, i=it: self.activate(i))
        h.addWidget(use)

        ldr = QPushButton("装加载器")
        ldr.setObjectName("Ghost")
        ldr.setCursor(Qt.PointingHandCursor)
        ldr.clicked.connect(lambda _=False, i=it: self.install_loader(i))
        h.addWidget(ldr)

        edit = icon_button("settings", PRIMARY_DARK, 15, "", "Soft", "编辑名称 / 备注 / 图标")
        edit.clicked.connect(lambda _=False, i=it: self.edit_instance(i))
        h.addWidget(edit)

        opend = icon_button("folder", PRIMARY_DARK, 15, "", "Soft", "打开实例目录")
        opend.clicked.connect(lambda _=False, i=it: self.open_dir(i))
        h.addWidget(opend)

        dup = icon_button("pack", PRIMARY_DARK, 15, "", "Soft", "复制实例")
        dup.clicked.connect(lambda _=False, i=it: self.duplicate(i))
        h.addWidget(dup)

        rm = icon_button("close", "#8B95A3", 14, "", "Soft", "删除实例")
        rm.clicked.connect(lambda _=False, i=it: self.remove(i))
        h.addWidget(rm)
        return card

    # ---------------- 操作 ----------------
    def activate(self, it):
        instances.set_current(it["id"])
        d = instances.instance_dir(it)
        cfg["game_dir"] = str(d)
        if it.get("version"):
            cfg["last_version"] = it["version"]
        cfg.save()
        self.refresh()
        try:
            self.win.refresh_all()
        except Exception:
            pass

    def new_instance(self):
        dlg = NewInstanceDialog(self.win)
        if dlg.exec() != QDialog.Accepted:
            return
        data = dlg.result_data()
        if not data["version"]:
            return
        name = data["name"] or f"{data['version']} 实例"
        inst = instances.create(name, data["version"], data["loader"])
        self.activate(inst)
        self.refresh()
        if data["install_now"]:
            self._install_flow(data["version"], data["loader"], data["loader_version"])

    def _install_flow(self, mc_version, loader, loader_ver):
        def work(sig):
            log = log_to(sig)
            prog = progress_to(sig)
            res = install.install_version(mc_version, on_progress=prog, on_log=log,
                                          use_mirror=bool(cfg.get("use_mirror", True)))
            if loader and loader != "原版":
                log(f"正在安装 {loader} …")
                vid = loaders.install(loader, mc_version, loader_ver,
                                      java_path=res.get("java") or "",
                                      on_progress=prog, on_log=log)
                inst = instances.current()
                if inst:
                    instances.update(inst["id"], version=vid or inst.get("version"),
                                     loader=loader, loader_version=loader_ver)
                    cfg["last_version"] = vid or mc_version
                    cfg.save()
                log(f"实例已指向 {vid}")
            return res

        dlg = ProgressDialog(self.win, f"安装 {mc_version} · {loader}", work,
                             on_done=lambda _r: self.refresh())
        dlg.exec()
        self.refresh()

    def install_loader(self, it):
        mc = it.get("version") or ""
        if not mc:
            self.sub.setText("这个实例还没有绑定游戏版本，先编辑实例选一个版本")
            return
        dlg = LoaderDialog(self.win, self, mc)
        dlg.current_inst = it
        dlg.exec()

    def open_dir(self, it):
        d = instances.instance_dir(it)
        instances.ensure_layout(d)
        try:
            open_path(d)
        except Exception as e:  # noqa: BLE001
            self.sub.setText(f"打不开目录：{e}")

    def edit_instance(self, it):
        dlg = EditInstanceDialog(self.win, it)
        if dlg.exec() != QDialog.Accepted:
            return
        data = dlg.result_data()
        instances.update(it["id"], **data)
        if instances.current().get("id") == it["id"]:
            if data.get("version"):
                cfg["last_version"] = data["version"]
            cfg.save()
        self.refresh()
        self.win.refresh_all()

    def duplicate(self, it):
        try:
            new = instances.duplicate(it["id"], (it.get("name") or "实例") + " 副本")
            instances.set_current(new["id"])
        except Exception as e:
            self.sub.setText(f"复制失败：{e}")
            return
        self.refresh()
        self.win.refresh_all()

    def remove(self, it):
        if it.get("id") == "default":
            self.sub.setText("默认实例不能删除")
            return
        try:
            instances.delete(it["id"], remove_files=True)
        except Exception as e:
            self.sub.setText(f"删除失败：{e}")
            return
        cur = instances.current()
        if cur:
            cfg["game_dir"] = str(instances.instance_dir(cur))
            cfg.save()
        self.refresh()
        self.win.refresh_all()


class LoaderDialog(QDialog):
    """给已有实例装加载器。"""

    def __init__(self, win, page, mc_version):
        super().__init__(win)
        self.win = win
        self.page = page
        self.mc = mc_version
        self.current_inst = None
        self.setWindowTitle("安装加载器")
        self.setFixedWidth(440)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(12)
        lay.addWidget(label(f"为 {mc_version} 安装加载器", "H1"))
        lay.addWidget(label("装好后实例里就能直接放 mod / 光影", "Muted"))

        row = QHBoxLayout()
        col1 = QVBoxLayout()
        col1.setSpacing(4)
        col1.addWidget(label("加载器", "H3"))
        self.loader = QComboBox()
        self.loader.addItems([n for n in LOADER_NAMES if n != "原版"])
        self.loader.currentTextChanged.connect(self.load_versions)
        col1.addWidget(self.loader)
        row.addLayout(col1)
        col2 = QVBoxLayout()
        col2.setSpacing(4)
        col2.addWidget(label("版本", "H3"))
        self.ver = QComboBox()
        col2.addWidget(self.ver)
        row.addLayout(col2)
        lay.addLayout(row)

        self.status = label("", "MutedSm")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)

        row2 = QHBoxLayout()
        row2.addStretch(1)
        cancel = QPushButton("取消")
        cancel.setObjectName("Ghost")
        cancel.clicked.connect(self.reject)
        row2.addWidget(cancel)
        ok = QPushButton("开始安装")
        ok.setObjectName("Primary")
        ok.clicked.connect(self.run_install)
        row2.addWidget(ok)
        lay.addLayout(row2)

        QTimer.singleShot(80, self.load_versions)

    def load_versions(self):
        name = self.loader.currentText()
        self.ver.clear()
        self.ver.addItem("最新", "")
        self.status.setText("正在获取可用版本…")

        def work(sig):
            return loaders.versions_for(name, self.mc)

        job = run_job(work)
        job.signals.done.connect(self._filled)
        job.signals.error.connect(lambda e: self.status.setText("获取失败：" + str(e)[:80]))

    def _filled(self, vers):
        self.ver.clear()
        self.ver.addItem("最新", "")
        for v in (vers or [])[:40]:
            self.ver.addItem(v, v)
        self.status.setText(f"共 {len(vers or [])} 个可用版本")

    def run_install(self):
        name = self.loader.currentText()
        ver = self.ver.currentData() or ""

        inst = self.page.current_inst

        def work(sig):
            log = log_to(sig)
            prog = progress_to(sig)
            return loaders.install(name, self.mc, ver, on_progress=prog, on_log=log,
                                   game_dir=str(instances.instance_dir(inst)) if inst else "")

        def done(vid):
            if inst and vid:
                instances.update(inst["id"], version=vid, loader=name,
                                 loader_version=ver)
                if instances.current().get("id") == inst["id"]:
                    cfg["last_version"] = vid
                    cfg.save()
            self.page.refresh()

        dlg = ProgressDialog(self.win, f"安装 {name} {ver or '最新'}", work, on_done=done)
        dlg.exec()
        self.accept()


class EditInstanceDialog(QDialog):
    """编辑实例：名称、备注、版本、加载器、图标。"""

    def __init__(self, win, inst):
        super().__init__(win)
        self.win = win
        self.inst = dict(inst)
        self.icon_path = inst.get("icon") or ""
        self.setWindowTitle("编辑实例")
        self.setFixedWidth(520)
        self.setStyleSheet(f"QDialog{{background:{CARD};}}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(12)
        lay.addWidget(label("编辑实例", "H1"))

        top = QHBoxLayout()
        top.setSpacing(12)
        self.preview = QLabel()
        self.preview.setFixedSize(52, 52)
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setStyleSheet(f"background:{PRIMARY_SOFT}; border-radius:13px;")
        top.addWidget(self.preview)
        pick = QPushButton("选择图标")
        pick.setObjectName("Ghost")
        pick.clicked.connect(self._pick_icon)
        top.addWidget(pick)
        reset = QPushButton("恢复默认")
        reset.setObjectName("Ghost")
        reset.clicked.connect(self._reset_icon)
        top.addWidget(reset)
        top.addStretch(1)
        lay.addLayout(top)

        lay.addWidget(label("名称", "H3"))
        self.name = QLineEdit(inst.get("name") or "")
        lay.addWidget(self.name)

        lay.addWidget(label("备注", "H3"))
        self.note = QLineEdit(inst.get("note") or "")
        self.note.setPlaceholderText("例如：和朋友联机用的整合 / 只装光影")
        lay.addWidget(self.note)

        row = QHBoxLayout()
        row.setSpacing(10)
        c1 = QVBoxLayout()
        c1.setSpacing(4)
        c1.addWidget(label("游戏版本", "H3"))
        self.version = QComboBox()
        self.version.setEditable(True)
        self.version.setMinimumWidth(160)
        c1.addWidget(self.version)
        row.addLayout(c1)
        c2 = QVBoxLayout()
        c2.setSpacing(4)
        c2.addWidget(label("加载器", "H3"))
        self.loader = QComboBox()
        self.loader.addItems(LOADER_NAMES)
        c2.addWidget(self.loader)
        row.addLayout(c2)
        c3 = QVBoxLayout()
        c3.setSpacing(4)
        c3.addWidget(label("加载器版本", "H3"))
        self.loader_ver = QComboBox()
        c3.addWidget(self.loader_ver)
        row.addLayout(c3)
        lay.addLayout(row)

        row2 = QHBoxLayout()
        row2.addStretch(1)
        cancel = QPushButton("取消")
        cancel.setObjectName("Ghost")
        cancel.clicked.connect(self.reject)
        row2.addWidget(cancel)
        ok = QPushButton("保存")
        ok.setObjectName("Primary")
        ok.clicked.connect(self.accept)
        row2.addWidget(ok)
        lay.addLayout(row2)

        self._paint_icon()
        QTimer.singleShot(50, self._fill)

    def _paint_icon(self):
        if self.icon_path and os.path.exists(self.icon_path):
            pm = QPixmap(self.icon_path)
            if not pm.isNull():
                self.preview.setPixmap(pm.scaled(48, 48, Qt.KeepAspectRatioByExpanding,
                                                 Qt.SmoothTransformation))
                return
        self.preview.setPixmap(make_icon("pack", PRIMARY_DARK, 24).pixmap(24, 24))

    def _pick_icon(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择实例图标", "",
                                              "图片 (*.png *.jpg *.jpeg *.ico)")
        if not path:
            return
        try:
            icons_dir = DATA_DIR / "icons"
            icons_dir.mkdir(parents=True, exist_ok=True)
            dest = icons_dir / f"{self.inst['id']}.png"
            pm = QPixmap(path)
            if not pm.isNull():
                pm = pm.scaled(128, 128, Qt.KeepAspectRatioByExpanding,
                               Qt.SmoothTransformation)
                pm.save(str(dest), "PNG")
            else:
                shutil.copy2(path, dest)
            self.icon_path = str(dest)
        except Exception:
            self.icon_path = path
        self._paint_icon()

    def _reset_icon(self):
        self.icon_path = ""
        self._paint_icon()

    def _fill(self):
        if not self.win.manifest:
            self.win.ensure_manifest(lambda _: self._fill())
            return
        cur = self.inst.get("version") or ""
        self.version.clear()
        if cur:
            self.version.addItem(cur, cur)
        for v in (self.win.manifest.get("versions") or [])[:200]:
            if v["id"] != cur:
                self.version.addItem(v["id"], v["id"])
        self.version.setCurrentText(cur)
        lname = self.inst.get("loader") or "原版"
        idx = self.loader.findText({"": "原版"}.get(lname, lname))
        self.loader.setCurrentIndex(max(0, idx))
        QTimer.singleShot(50, self._load_loader_versions)

    def _load_loader_versions(self):
        name = self.loader.currentText()
        cur = self.inst.get("loader_version") or ""
        self.loader_ver.clear()
        self.loader_ver.addItem("最新", "")
        if cur:
            self.loader_ver.addItem(cur, cur)
            self.loader_ver.setCurrentIndex(1)
        if name == "原版":
            return
        mc = self.version.currentText().strip()

        def work(sig):
            return loaders.versions_for(name, mc)

        job = run_job(work)
        job.signals.done.connect(self._add_loader_versions)

    def _add_loader_versions(self, vers):
        cur = self.loader_ver.currentData() or ""
        seen = {self.loader_ver.itemData(i) for i in range(self.loader_ver.count())}
        for v in (vers or [])[:40]:
            if v not in seen:
                self.loader_ver.addItem(v, v)

    def result_data(self):
        name = self.loader.currentText()
        return {
            "name": self.name.text().strip() or self.inst.get("name"),
            "note": self.note.text().strip(),
            "icon": self.icon_path,
            "version": self.version.currentText().strip(),
            "loader": "" if name == "原版" else name,
            "loader_version": self.loader_ver.currentData() or "",
        }

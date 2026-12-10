"""项目详情弹窗：简介 + 版本列表 + 指定版本安装。"""
import re

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (QComboBox, QDialog, QFrame, QHBoxLayout, QLabel,
                               QListWidget, QListWidgetItem, QPushButton,
                               QSizePolicy, QTextBrowser, QVBoxLayout, QWidget)

from core import mods as mods_api
from .theme import (BORDER, CARD, INK, MUTED, PRIMARY, PRIMARY_DARK,
                    PRIMARY_SOFT, Badge, HLine, icon_button, label)
from .workers import run_job

TYPE_LABEL = {"mod": "模组", "resourcepack": "资源包",
              "shader": "光影", "datapack": "数据包"}


def _plain(md: str) -> str:
    """把 Modrinth 的 Markdown 简介粗略转成可读纯文本。"""
    if not md:
        return ""
    t = md.replace("\r\n", "\n")
    t = re.sub(r"<[^>]+>", "", t)
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", t)
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)
    t = re.sub(r"^#{1,6}\s*", "", t, flags=re.M)
    t = re.sub(r"^>\s?", "", t, flags=re.M)
    t = t.replace("**", "").replace("__", "").replace("`", "")
    t = re.sub(r"(?m)^\s*[-*_=]{3,}\s*$", "", t)      # 去掉分隔线
    t = re.sub(r"(?m)^\s*[-*]\s+", "· ", t)           # 列表符号统一
    t = re.sub(r"[ \t]{2,}", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    t = re.sub(r"\n\s*\n\s*\n+", "\n\n", t)
    return t.strip()


class ProjectDetailDialog(QDialog):
    def __init__(self, win, hit, project_type="mod", mc_version="", loader="",
                 on_installed=None):
        super().__init__(win)
        self.win = win
        self.hit = dict(hit)
        self.pid = hit.get("id")
        self.project_type = project_type
        self.mc_version = mc_version or ""
        self.loader = loader or ""
        self.on_installed = on_installed
        self.versions = []
        self.detail = {}

        self.setWindowTitle(f"详情 · {hit.get('title') or ''}")
        self.resize(760, 640)
        self.setStyleSheet(f"QDialog{{background:{CARD};}}")

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(12)
        self.cover = QLabel()
        self.cover.setFixedSize(64, 64)
        self.cover.setAlignment(Qt.AlignCenter)
        self.cover.setStyleSheet(
            f"background:{PRIMARY_SOFT}; border-radius:14px; color:{PRIMARY_DARK};"
            "font-weight:700; font-size:22px;")
        self.cover.setText((hit.get("title") or "?")[:1].upper())
        head.addWidget(self.cover, 0, Qt.AlignTop)

        info = QVBoxLayout()
        info.setSpacing(3)
        self.title_lb = QLabel(hit.get("title") or "")
        self.title_lb.setStyleSheet("font-size:17px; font-weight:700;")
        info.addWidget(self.title_lb)
        meta = QHBoxLayout()
        meta.setSpacing(6)
        self.author_lb = label(f"by {hit.get('author') or '未知'}", "MutedSm")
        meta.addWidget(self.author_lb)
        meta.addWidget(label("·", "MutedSm"))
        self.dl_lb = label(self._fmt(hit.get("downloads", 0)), "MutedSm")
        meta.addWidget(self.dl_lb)
        meta.addWidget(label("·", "MutedSm"))
        meta.addWidget(label(TYPE_LABEL.get(project_type, "模组"), "MutedSm"))
        meta.addStretch(1)
        info.addLayout(meta)

        self.cat_row = QHBoxLayout()
        self.cat_row.setSpacing(5)
        self.cat_host = QWidget()
        self.cat_host.setLayout(self.cat_row)
        self.cat_row.setContentsMargins(0, 2, 0, 0)
        info.addWidget(self.cat_host)
        head.addLayout(info, 1)

        right = QVBoxLayout()
        right.setSpacing(6)
        self.open_btn = QPushButton("打开网页")
        self.open_btn.setObjectName("Ghost")
        self.open_btn.setCursor(Qt.PointingHandCursor)
        self.open_btn.clicked.connect(self._open_web)
        right.addWidget(self.open_btn)
        close = icon_button("close", "#8B95A3", 14, "", "Ghost", "关闭")
        close.clicked.connect(self.accept)
        right.addWidget(close, 0, Qt.AlignRight)
        head.addLayout(right, 0)
        root.addLayout(head)

        root.addWidget(HLine())

        body_row = QHBoxLayout()
        body_row.setSpacing(14)
        self.desc = QTextBrowser()
        self.desc.setOpenExternalLinks(False)
        self.desc.setFrameShape(QFrame.NoFrame)
        self.desc.setStyleSheet(
            f"QTextBrowser{{background:{CARD}; border:none; color:{INK};"
            "font-size:12.5px;}}")
        self.desc.setPlainText("正在加载简介…")
        body_row.addWidget(self.desc, 1)

        side = QVBoxLayout()
        side.setSpacing(8)
        side.addWidget(label("选择版本", "H3"))
        self.filter_mc = QComboBox()
        self.filter_ld = QComboBox()
        for cb in (self.filter_mc, self.filter_ld):
            cb.setFixedWidth(200)
            cb.currentIndexChanged.connect(self._refill)
        side.addWidget(label("游戏版本", "MutedSm"))
        side.addWidget(self.filter_mc)
        side.addWidget(label("加载器", "MutedSm"))
        side.addWidget(self.filter_ld)
        self.hint = label("按当前实例 26.2 / Fabric 默认筛选", "MutedSm")
        self.hint.setWordWrap(True)
        self.hint.setFixedWidth(200)
        side.addWidget(self.hint)
        body_row.addLayout(side, 0)
        root.addLayout(body_row, 1)

        root.addWidget(label("版本列表（双击直接安装）", "MutedSm"))
        self.vlist = QListWidget()
        self.vlist.setFixedHeight(170)
        self.vlist.setStyleSheet(
            f"QListWidget{{background:{CARD}; border:1px solid {BORDER};"
            "border-radius:10px; padding:4px; font-size:12.5px; outline:none;}"
            f" QListWidget::item{{padding:6px 8px; color:{INK};"
            " border-radius:7px;}"
            f" QListWidget::item:selected{{background:{PRIMARY_SOFT};"
            f" color:{PRIMARY_DARK};}}"
            f" QListWidget::item:hover{{background:{PRIMARY_SOFT};}}")
        self.vlist.itemDoubleClicked.connect(lambda _i: self.install_selected())
        root.addWidget(self.vlist)

        foot = QHBoxLayout()
        self.status = label("", "MutedSm")
        self.status.setWordWrap(True)
        foot.addWidget(self.status, 1)
        self.inst_btn = QPushButton("安装所选版本")
        self.inst_btn.setObjectName("Primary")
        self.inst_btn.setCursor(Qt.PointingHandCursor)
        self.inst_btn.setFixedHeight(34)
        self.inst_btn.clicked.connect(self.install_selected)
        foot.addWidget(self.inst_btn)
        root.addLayout(foot)

        self._load()

    # ---------------------------------------------------------------- 数据
    def _fmt(self, n):
        try:
            n = int(n)
        except Exception:
            return ""
        if n >= 1_000_000:
            return f"{n / 1_000_000:.1f}M 下载"
        if n >= 1_000:
            return f"{n / 1_000:.0f}K 下载"
        return f"{n} 下载"

    def _open_web(self):
        slug = self.detail.get("slug") or self.hit.get("slug") or self.pid
        QDesktopServices.openUrl(QUrl(f"https://modrinth.com/project/{slug}"))

    def _load(self):
        def work(sig):
            d = mods_api.project(self.pid)
            vs = mods_api.all_versions(self.pid)
            return {"detail": d, "versions": vs}

        job = run_job(work)
        job.signals.done.connect(self._apply)
        job.signals.error.connect(lambda m: self.desc.setPlainText("加载失败：" + str(m)))

    def _apply(self, data):
        self.detail = data.get("detail") or {}
        self.versions = data.get("versions") or []
        d = self.detail
        if d.get("title"):
            self.title_lb.setText(d["title"])
        self.dl_lb.setText(self._fmt(d.get("downloads", 0)))
        self.desc.setPlainText(_plain(d.get("body"))[:6000] or (d.get("description") or ""))

        if d.get("icon"):
            self._load_icon(d["icon"])

        cats = d.get("categories") or self.hit.get("categories") or []
        while self.cat_row.count():
            w = self.cat_row.takeAt(0).widget()
            if w:
                w.deleteLater()
        for c in cats[:5]:
            self.cat_row.addWidget(Badge(c, "gray"))
        self.cat_row.addStretch(1)

        # 筛选项
        mcs, lds = set(), set()
        for v in self.versions:
            mcs.update(v.get("game_versions") or [])
            lds.update(v.get("loaders") or [])

        def fill(cb, items, prefer):
            cb.blockSignals(True)
            cb.clear()
            cb.addItem("全部", "")
            for it in items:
                cb.addItem(it, it)
            idx = cb.findData(prefer) if prefer else -1
            cb.setCurrentIndex(idx if idx >= 0 else 0)
            cb.blockSignals(False)

        fill(self.filter_mc, self._sort_mc(mcs), self.mc_version)
        fill(self.filter_ld, sorted(lds), self.loader if self.project_type == "mod" else "")
        self.hint.setText(
            f"当前实例：{self.mc_version or '未选'} / {self.loader or '原版'}"
            if self.project_type == "mod"
            else f"当前游戏版本：{self.mc_version or '未选'}")
        self._refill()

    def _sort_mc(self, items):
        def key(v):
            parts = re.split(r"[.\-]", v)
            return [int(p) if p.isdigit() else 0 for p in parts[:4]] + [v]
        rel = [x for x in items if re.match(r"^\d+(\.\d+)?$", x)]
        snap = [x for x in items if x not in rel]
        return sorted(rel, key=key, reverse=True) + sorted(snap, reverse=True)

    def _filtered(self):
        mc = self.filter_mc.currentData() or ""
        ld = self.filter_ld.currentData() or ""
        out = []
        for v in self.versions:
            if mc and mc not in (v.get("game_versions") or []):
                continue
            if ld and ld not in (v.get("loaders") or []):
                continue
            out.append(v)
        return out

    def _refill(self):
        self.vlist.clear()
        items = self._filtered()
        if not items:
            it = QListWidgetItem("没有匹配该筛选条件的版本")
            it.setFlags(Qt.NoItemFlags)
            self.vlist.addItem(it)
            self.inst_btn.setEnabled(False)
            self.status.setText("换个游戏版本或加载器再试")
            return
        self.inst_btn.setEnabled(True)
        for v in items:
            gv = ", ".join((v.get("game_versions") or [])[:3])
            lds = "/".join(v.get("loaders") or [])
            date = v.get("date") or ""
            name = v.get("name") or v.get("version_number")
            txt = f"{name}    {gv}    {lds}    {date}"
            it = QListWidgetItem(txt)
            it.setData(Qt.UserRole, v)
            if v.get("channel") and v["channel"] != "release":
                it.setText(txt + f"    [{v['channel']}]")
            self.vlist.addItem(it)
        self.vlist.setCurrentRow(0)
        self.status.setText(f"共 {len(items)} 个版本")

    # ---------------------------------------------------------------- 安装
    def install_selected(self):
        it = self.vlist.currentItem()
        if not it or not it.data(Qt.UserRole):
            return
        ver = it.data(Qt.UserRole)
        ptype = self.project_type
        self.inst_btn.setEnabled(False)
        self.inst_btn.setText("安装中…")
        self.status.setText(f"正在下载 {ver.get('filename') or ver.get('name')}…")

        def work(sig):
            return mods_api.install_version_obj(ver, ptype, mods_dir=None,
                                                on_log=lambda s: None)

        job = run_job(work)

        def done(path):
            self.inst_btn.setEnabled(True)
            self.inst_btn.setText("再装一次")
            self.status.setText(f"已保存到 {path}")
            try:
                if self.win is not None:
                    self.win.show_toast("下载完成", f"{ver.get('filename') or ver.get('name')}"[:60])
            except Exception:
                pass
            if self.on_installed:
                try:
                    self.on_installed()
                except Exception:
                    pass

        def failed(msg):
            self.inst_btn.setEnabled(True)
            self.inst_btn.setText("安装所选版本")
            self.status.setText("安装失败：" + str(msg).splitlines()[0][:90])

        job.signals.done.connect(done)
        job.signals.error.connect(failed)

    def _load_icon(self, url):
        def work(sig):
            return mods_api.fetch_icon(url)

        job = run_job(work)

        def apply(data):
            if not data:
                return
            pm = QPixmap()
            if pm.loadFromData(data):
                pm = pm.scaled(64, 64, Qt.KeepAspectRatioByExpanding,
                               Qt.SmoothTransformation)
                self.cover.setText("")
                self.cover.setPixmap(pm)

        job.signals.done.connect(apply)
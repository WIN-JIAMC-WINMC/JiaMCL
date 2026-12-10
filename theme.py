"""浅色简约主题：多套配色 + 全局样式表 + 自绘控件。

设计原则：白底卡片 + 1px 浅灰描边 + 单一强调色，不用大面积渐变与重阴影。
配色通过 set_theme() 切换，样式表按当前配色重新生成。
"""
import os

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QIcon, QImage, QLinearGradient,
                           QPainter, QPainterPath, QPen, QPixmap)
from PySide6.QtWidgets import (QApplication, QFrame, QGraphicsDropShadowEffect,
                               QLabel, QPushButton, QSizePolicy, QWidget)

from core.config import DATA_DIR
from core.plat import font_stack_css, mono_stack_css, ui_font_name

FONT = font_stack_css()
MONO_FONT = mono_stack_css()

# 每套主题的键：强调色三档 + 淡底 + 文字/描边/背景
PALETTES = {
    "sakura": {
        "label": "樱粉",
        "primary": "#E9558A", "primary_dark": "#C33F6F", "primary_light": "#F5A7C2",
        "primary_soft": "#FDF0F5", "ink": "#1F2937", "muted": "#8B95A3",
        "border": "#E9EDF3", "page_bg": "#F6F7F9", "card": "#FFFFFF",
        "swatch": "#E9558A",
    },
    "mist": {
        "label": "雾蓝",
        "primary": "#4F7CF7", "primary_dark": "#3A5FCB", "primary_light": "#A9BFF6",
        "primary_soft": "#EEF3FE", "ink": "#1B2433", "muted": "#8792A3",
        "border": "#E6EBF3", "page_bg": "#F5F7FB", "card": "#FFFFFF",
        "swatch": "#4F7CF7",
    },
    "mint": {
        "label": "薄荷",
        "primary": "#1FA97C", "primary_dark": "#17845F", "primary_light": "#A5DFC8",
        "primary_soft": "#ECF8F3", "ink": "#17292A", "muted": "#7F9490",
        "border": "#E5EFEA", "page_bg": "#F5FAF7", "card": "#FFFFFF",
        "swatch": "#1FA97C",
    },
    "dune": {
        "label": "暖沙",
        "primary": "#C97B4A", "primary_dark": "#A45F34", "primary_light": "#EAC2A5",
        "primary_soft": "#FBF1EA", "ink": "#2A2320", "muted": "#8E837C",
        "border": "#EFE9E3", "page_bg": "#F8F5F2", "card": "#FFFFFF",
        "swatch": "#C97B4A",
    },
}
GLASS = False                     # 灵动视效（液态玻璃）开关
DEFAULT_THEME = "sakura"
_CURRENT = dict(PALETTES[DEFAULT_THEME])
_CURRENT_NAME = DEFAULT_THEME

PRIMARY = _CURRENT["primary"]
PRIMARY_DARK = _CURRENT["primary_dark"]
PRIMARY_LIGHT = _CURRENT["primary_light"]
PRIMARY_SOFT = _CURRENT["primary_soft"]
BORDER = _CURRENT["border"]
INK = _CURRENT["ink"]
MUTED = _CURRENT["muted"]
CARD = _CURRENT["card"]
PAGE_BG = _CURRENT["page_bg"]
DANGER = "#E5484D"

_KEYS = ("primary", "primary_dark", "primary_light", "primary_soft",
         "ink", "muted", "border", "page_bg", "card")


def _arrow_asset() -> str:
    """生成下拉箭头小图，供样式表引用。"""
    path = DATA_DIR / "ui_arrow.png"
    if not path.exists():
        size = 24
        img = QImage(size, size, QImage.Format_ARGB32)
        img.fill(Qt.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor("#98A2B3"), 2.0)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.drawLine(QPointF(7, 9), QPointF(12, 15))
        p.drawLine(QPointF(12, 15), QPointF(17, 9))
        p.end()
        try:
            img.save(str(path))
        except Exception:
            return ""
    return str(path).replace("\\", "/")


_ARROW = _arrow_asset()


def build_qss(p=None) -> str:
    c = p or _CURRENT
    primary, dark, light = c["primary"], c["primary_dark"], c["primary_light"]
    soft, ink, muted = c["primary_soft"], c["ink"], c["muted"]
    border, page_bg, card = c["border"], c["page_bg"], c["card"]
    hover = QColor(primary).lighter(108).name()
    faint = QColor(primary).lighter(178).name()
    base = f"""
QWidget {{
    color: {ink};
    font-family: {FONT};
    font-size: 13px;
}}
QLabel {{ background: transparent; }}

#Card {{
    background: {card};
    border: 1px solid {border};
    border-radius: 14px;
}}
#CardSoft {{
    background: #FBFCFE;
    border: 1px solid #EFF2F7;
    border-radius: 12px;
}}
#Transparent {{ background: transparent; border: none; }}

QLabel#H1 {{ font-size: 21px; font-weight: 700; color: {ink}; }}
QLabel#H2 {{ font-size: 15px; font-weight: 700; color: {ink}; }}
QLabel#H3 {{ font-size: 13px; font-weight: 600; color: {ink}; }}
QLabel#Muted {{ color: {muted}; font-size: 12px; }}
QLabel#MutedSm {{ color: {muted}; font-size: 11px; }}
QLabel#Accent {{ color: {dark}; font-weight: 600; }}
QLabel#BigNumber {{ font-size: 19px; font-weight: 700; color: {ink}; }}

QPushButton {{
    border: none;
    outline: none;
}}
QPushButton#Primary {{
    background: {primary};
    color: #FFFFFF;
    font-weight: 600;
    border-radius: 10px;
    padding: 8px 18px;
}}
QPushButton#Primary:hover {{ background: {hover}; }}
QPushButton#Primary:pressed {{ background: {dark}; }}
QPushButton#Primary:disabled {{ background: {faint}; color: #FFFFFF; }}

QPushButton#Ghost {{
    background: {card};
    color: #4B5563;
    border: 1px solid #E3E8EF;
    border-radius: 10px;
    padding: 7px 16px;
    font-weight: 600;
}}
QPushButton#Ghost:hover {{ background: #FAFBFC; border-color: #D5DBE5; color: {ink}; }}
QPushButton#Ghost:disabled {{ color: #B6BEC9; border-color: #EEF1F5; background: #FCFCFD; }}

QPushButton#Soft {{
    background: transparent;
    color: {muted};
    border-radius: 8px;
    padding: 5px 12px;
}}
QPushButton#Soft:hover {{ background: {soft}; color: {dark}; }}

QPushButton#NavItem {{
    background: transparent;
    color: #5B6472;
    border-radius: 10px;
    padding-left: 14px;
    text-align: left;
    font-size: 13.5px;
    font-weight: 600;
    min-height: 42px;
}}
QPushButton#NavItem:hover {{ background: #F4F6F9; color: {ink}; }}
QPushButton#NavItem:checked {{
    background: {soft};
    color: {dark};
}}

QPushButton#Tab {{
    background: transparent;
    color: {muted};
    border-radius: 8px;
    padding: 0 14px;
    min-height: 30px;
    font-weight: 600;
}}
QPushButton#Tab:hover {{ color: {ink}; }}
QPushButton#Tab:checked {{ background: {card}; color: {dark}; }}

QLineEdit, QComboBox {{
    background: {card};
    border: 1px solid #E3E8EF;
    border-radius: 10px;
    padding: 7px 12px;
    min-height: 22px;
    selection-background-color: {light};
    selection-color: #FFFFFF;
}}
QLineEdit:focus, QComboBox:focus {{ border: 1px solid {primary}; }}
QLineEdit:disabled {{ color: #B6BEC9; background: #FAFBFC; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox::down-arrow {{
    image: url({_ARROW});
    width: 14px;
    height: 14px;
    margin-right: 8px;
}}
QComboBox QAbstractItemView {{
    background: {card};
    border: 1px solid {border};
    border-radius: 10px;
    padding: 4px;
    outline: none;
    selection-background-color: {soft};
    selection-color: {dark};
}}

QProgressBar {{
    background: #EEF1F5;
    border: none;
    border-radius: 4px;
    height: 8px;
    text-align: center;
    color: transparent;
}}
QProgressBar::chunk {{
    border-radius: 4px;
    background: {primary};
}}

QPlainTextEdit#Log {{
    background: #FBFCFD;
    color: #4B5563;
    border: 1px solid #EEF1F5;
    border-radius: 10px;
    padding: 10px;
    font-family: {MONO_FONT};
    font-size: 11.5px;
    selection-background-color: {soft};
    selection-color: {ink};
}}

QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}

QScrollBar:vertical {{
    background: transparent; width: 8px; margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: #DCE1E9; border-radius: 4px; min-height: 32px;
}}
QScrollBar::handle:vertical:hover {{ background: #C7CEDA; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QScrollBar:horizontal {{ height: 0; }}

QSlider::groove:horizontal {{
    height: 5px; background: #EAEDF2; border-radius: 3px;
}}
QSlider::sub-page:horizontal {{
    background: {primary};
    border-radius: 3px;
}}
QSlider::handle:horizontal {{
    background: {card}; width: 15px; height: 15px; margin: -5px 0;
    border-radius: 8px; border: 3px solid {primary};
}}

QToolTip {{
    background: #2B3441; color: #F5F7FA; border: none;
    border-radius: 8px; padding: 6px 10px;
}}
"""
    if GLASS:
        base += _glass_qss()
    return base


def _glass_qss() -> str:
    """灵动视效（液态玻璃）：明显半透的磨砂面板 + 光边 + 渐变按钮。"""
    c = _CURRENT
    primary, dark = c["primary"], c["primary_dark"]
    ink, muted = c["ink"], c["muted"]
    light = c["primary_light"]
    return f"""
QLineEdit, QComboBox, QSpinBox {{
    background: rgba(255,255,255,0.42);
    border: 1.5px solid rgba(255,255,255,0.85);
    border-radius: 12px;
    padding: 6px 10px;
    color: {ink};
    selection-background-color: {primary};
}}
QLineEdit:hover, QComboBox:hover {{
    background: rgba(255,255,255,0.62);
}}
QLineEdit:focus, QComboBox:focus {{
    border: 1.5px solid {primary};
    background: rgba(255,255,255,0.78);
}}
QPushButton#Primary {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 {light}, stop:0.35 {primary}, stop:1 {dark});
    border: 1.5px solid rgba(255,255,255,0.72);
    border-radius: 13px;
    color: #FFFFFF;
    font-weight: 700;
}}
QPushButton#Primary:hover {{
    border: 1.5px solid #FFFFFF;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #FFFFFF, stop:0.3 {light}, stop:1 {primary});
}}
QPushButton#Primary:pressed {{
    background: {dark};
}}
QPushButton#Soft, QPushButton#Ghost {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(255,255,255,0.86), stop:1 rgba(255,255,255,0.52));
    border: 1.2px solid rgba(255,255,255,0.92);
    border-radius: 12px;
    color: {ink};
}}
QPushButton#Soft:hover, QPushButton#Ghost:hover {{
    background: rgba(255,255,255,0.95);
    border: 1.2px solid {light};
}}
QListWidget {{
    background: rgba(255,255,255,0.42);
    border: 1.2px solid rgba(255,255,255,0.88);
    border-radius: 14px;
}}
QListWidget::item:selected {{
    background: rgba(255,255,255,0.75);
    color: {ink};
}}
QScrollBar::handle:vertical {{
    background: rgba(255,255,255,0.85);
    border-radius: 4px;
}}
QToolTip {{ border-radius: 10px; }}
QLabel#Muted, QLabel#MutedSm {{ color: {muted}; }}
"""


def set_glass(on: bool) -> bool:
    """开关灵动视效，立即重建样式表并重绘。"""
    global GLASS
    GLASS = bool(on)
    app = QApplication.instance()
    if app is not None:
        app.setStyleSheet(build_qss(_CURRENT))
        for w in app.allWidgets():
            try:
                w.update()
            except RuntimeError:
                pass
    return GLASS


QSS = build_qss()


def current_theme() -> str:
    return _CURRENT_NAME


def theme_names():
    return [(k, v["label"]) for k, v in PALETTES.items()]


def resolve(color):
    """把基础配色里的颜色映射成当前主题下的颜色，其余原样返回。"""
    if color is None:
        return color
    s = str(color)
    base = PALETTES[DEFAULT_THEME]
    for k in _KEYS:
        if s.lower() == base[k].lower() and _CURRENT[k].lower() != s.lower():
            return _CURRENT[k]
    return s


def set_theme(name: str) -> str:
    """切换配色：更新全局样式、已存在的内联样式与自绘控件。"""
    global QSS, _CURRENT, PRIMARY, PRIMARY_DARK, PRIMARY_LIGHT, PRIMARY_SOFT
    global BORDER, INK, MUTED, CARD, PAGE_BG, _CURRENT_NAME

    if name not in PALETTES:
        name = DEFAULT_THEME
    old = dict(_CURRENT)
    new = PALETTES[name]
    _CURRENT = dict(new)
    _CURRENT_NAME = name

    PRIMARY = new["primary"]
    PRIMARY_DARK = new["primary_dark"]
    PRIMARY_LIGHT = new["primary_light"]
    PRIMARY_SOFT = new["primary_soft"]
    BORDER = new["border"]
    INK = new["ink"]
    MUTED = new["muted"]
    CARD = new["card"]
    PAGE_BG = new["page_bg"]
    QSS = build_qss(new)

    # 让后续新建的控件也拿到新配色（pages/main_window 里是 from ... import）
    import sys
    for mod_name in ("ui.pages", "ui.pages_extra", "ui.main_window", "ui.msa_dialog"):
        mod = sys.modules.get(mod_name)
        if mod is None:
            continue
        for attr, key in (("PRIMARY", "primary"), ("PRIMARY_DARK", "primary_dark"),
                          ("PRIMARY_LIGHT", "primary_light"), ("PRIMARY_SOFT", "primary_soft"),
                          ("BORDER", "border"), ("INK", "ink"), ("MUTED", "muted"),
                          ("PAGE_BG", "page_bg"), ("CARD", "card")):
            if hasattr(mod, attr):
                setattr(mod, attr, new[key])

    app = QApplication.instance()
    if app is not None:
        app.setStyleSheet(QSS)
        tr = {}
        for k in _KEYS:
            if old[k].lower() != new[k].lower():
                tr[old[k].lower()] = new[k]
        if tr:
            for w in app.allWidgets():
                try:
                    ss = w.styleSheet()
                except RuntimeError:
                    continue
                if not ss:
                    continue
                low = ss.lower()
                if any(o in low for o in tr):
                    for o, n in tr.items():
                        ss = ss.replace(o, n).replace(o.upper(), n)
                    w.setStyleSheet(ss)
                w.update()
    return name


def with_shadow(widget, blur=18, dy=3, color=(120, 132, 150, 26)):
    eff = QGraphicsDropShadowEffect(widget)
    eff.setBlurRadius(blur)
    eff.setOffset(0, dy)
    eff.setColor(QColor(*color))
    widget.setGraphicsEffect(eff)
    return eff


def make_icon(name: str, color: str = None, size: int = 20) -> QIcon:
    color = color or PRIMARY
    ss = 3
    pm = QPixmap(size * ss, size * ss)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(ss, ss)
    pen = QPen(QColor(color))
    pen.setWidthF(1.7)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    s = size
    c = s / 2

    if name == "play":
        path = QPainterPath()
        path.moveTo(s * 0.34, s * 0.2)
        path.lineTo(s * 0.82, c)
        path.lineTo(s * 0.34, s * 0.8)
        path.closeSubpath()
        p.setBrush(QColor(color))
        p.setPen(Qt.NoPen)
        p.drawPath(path)
    elif name == "pause":
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color))
        p.drawRoundedRect(QRectF(s * 0.3, s * 0.2, s * 0.14, s * 0.6), 1.6, 1.6)
        p.drawRoundedRect(QRectF(s * 0.56, s * 0.2, s * 0.14, s * 0.6), 1.6, 1.6)
    elif name == "prev":
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color))
        p.drawRoundedRect(QRectF(s * 0.2, s * 0.22, s * 0.09, s * 0.56), 1, 1)
        path = QPainterPath()
        path.moveTo(s * 0.8, s * 0.2)
        path.lineTo(s * 0.8, s * 0.8)
        path.lineTo(s * 0.36, c)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "next":
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color))
        p.drawRoundedRect(QRectF(s * 0.71, s * 0.22, s * 0.09, s * 0.56), 1, 1)
        path = QPainterPath()
        path.moveTo(s * 0.2, s * 0.2)
        path.lineTo(s * 0.2, s * 0.8)
        path.lineTo(s * 0.64, c)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "download":
        p.drawLine(QPointF(c, s * 0.18), QPointF(c, s * 0.62))
        p.drawLine(QPointF(c, s * 0.62), QPointF(s * 0.3, s * 0.38))
        p.drawLine(QPointF(c, s * 0.62), QPointF(s * 0.7, s * 0.38))
        p.drawLine(QPointF(s * 0.22, s * 0.82), QPointF(s * 0.78, s * 0.82))
    elif name == "mods":
        r = s * 0.15
        gap = s * 0.06
        box = (s - 2 * gap - 2 * r) / 2
        for i in range(2):
            for j in range(2):
                x = r + i * (box + gap)
                y = r + j * (box + gap)
                p.setBrush(QColor(color))
                p.setPen(Qt.NoPen)
                p.drawRoundedRect(QRectF(x, y, box, box), 2.4, 2.4)
    elif name == "java":
        p.drawRoundedRect(QRectF(s * 0.2, s * 0.38, s * 0.46, s * 0.34), 4, 4)
        p.drawLine(QPointF(s * 0.66, s * 0.46), QPointF(s * 0.82, s * 0.52))
        p.drawLine(QPointF(s * 0.82, s * 0.52), QPointF(s * 0.66, s * 0.62))
        p.drawLine(QPointF(s * 0.18, s * 0.82), QPointF(s * 0.8, s * 0.82))
        p.drawLine(QPointF(s * 0.36, s * 0.14), QPointF(s * 0.32, s * 0.26))
        p.drawLine(QPointF(s * 0.52, s * 0.14), QPointF(s * 0.48, s * 0.26))
    elif name == "settings":
        p.drawEllipse(QPointF(c, c), s * 0.16, s * 0.16)
        import math
        for i in range(8):
            a = math.pi * 2 * i / 8
            p.drawLine(QPointF(c + math.cos(a) * s * 0.26, c + math.sin(a) * s * 0.26),
                       QPointF(c + math.cos(a) * s * 0.38, c + math.sin(a) * s * 0.38))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(c, c), s * 0.34, s * 0.34)
    elif name == "close":
        p.drawLine(QPointF(s * 0.3, s * 0.3), QPointF(s * 0.7, s * 0.7))
        p.drawLine(QPointF(s * 0.7, s * 0.3), QPointF(s * 0.3, s * 0.7))
    elif name == "min":
        p.drawLine(QPointF(s * 0.28, c), QPointF(s * 0.72, c))
    elif name == "folder":
        p.drawRoundedRect(QRectF(s * 0.16, s * 0.34, s * 0.68, s * 0.42), 3, 3)
        p.drawLine(QPointF(s * 0.16, s * 0.34), QPointF(s * 0.36, s * 0.2))
        p.drawLine(QPointF(s * 0.36, s * 0.2), QPointF(s * 0.5, s * 0.34))
    elif name == "search":
        p.drawEllipse(QPointF(s * 0.44, s * 0.44), s * 0.24, s * 0.24)
        p.drawLine(QPointF(s * 0.62, s * 0.62), QPointF(s * 0.8, s * 0.8))
    elif name == "globe":
        p.drawEllipse(QPointF(c, c), s * 0.31, s * 0.31)
        p.drawEllipse(QPointF(c, c), s * 0.13, s * 0.31)
        p.drawLine(QPointF(s * 0.19, c), QPointF(s * 0.81, c))
    elif name == "user":
        p.drawEllipse(QPointF(c, s * 0.36), s * 0.16, s * 0.16)
        path = QPainterPath()
        path.moveTo(s * 0.2, s * 0.82)
        path.cubicTo(s * 0.22, s * 0.56, s * 0.78, s * 0.56, s * 0.8, s * 0.82)
        p.drawPath(path)
    elif name == "pack":
        p.drawRoundedRect(QRectF(s * 0.18, s * 0.28, s * 0.64, s * 0.48), 3, 3)
        p.drawLine(QPointF(s * 0.18, s * 0.44), QPointF(s * 0.82, s * 0.44))
        p.drawLine(QPointF(c, s * 0.44), QPointF(c, s * 0.76))
    elif name == "music":
        # 双音符
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color))
        p.drawEllipse(QPointF(s * 0.29, s * 0.74), s * 0.14, s * 0.11)
        p.drawEllipse(QPointF(s * 0.69, s * 0.66), s * 0.14, s * 0.11)
        p.setBrush(Qt.NoBrush)
        p.setPen(pen)
        p.drawLine(QPointF(s * 0.43, s * 0.74), QPointF(s * 0.43, s * 0.22))
        p.drawLine(QPointF(s * 0.83, s * 0.66), QPointF(s * 0.83, s * 0.16))
        p.drawLine(QPointF(s * 0.43, s * 0.22), QPointF(s * 0.83, s * 0.16))
    elif name == "refresh":
        p.drawArc(QRectF(s * 0.2, s * 0.2, s * 0.6, s * 0.6), 60 * 16, 280 * 16)
        p.drawLine(QPointF(s * 0.45, s * 0.12), QPointF(s * 0.74, s * 0.19))
        p.drawLine(QPointF(s * 0.74, s * 0.19), QPointF(s * 0.76, s * 0.46))
    elif name == "ai":
        # 四角星 + 小点，代表 AI
        p.drawLine(QPointF(c, s * 0.16), QPointF(c, s * 0.54))
        p.drawLine(QPointF(s * 0.16, c), QPointF(s * 0.54, c))
        p.drawLine(QPointF(s * 0.3, s * 0.3), QPointF(s * 0.4, s * 0.4))
        p.drawLine(QPointF(s * 0.4, s * 0.3), QPointF(s * 0.3, s * 0.4))
        p.setBrush(QColor(color))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(s * 0.74, s * 0.72), s * 0.1, s * 0.1)
    p.end()
    pm.setDevicePixelRatio(ss)
    return QIcon(pm)


class Card(QFrame):
    """自绘卡片：不依赖样式表，父容器的 background 设置不会影响它。"""

    def __init__(self, parent=None, soft=False, shadow=False, radius=14,
                 fill=None, border=None):
        super().__init__(parent)
        self.radius = radius
        self._fill = QColor(resolve(fill or ("#FBFCFE" if soft else "#FFFFFF")))
        self._border = QColor(resolve(border if border is not None else
                                      ("#EFF2F7" if soft else BORDER)))
        self.setObjectName("CardSoft" if soft else "Card")
        if shadow:
            with_shadow(self, blur=16, dy=2, color=(120, 132, 150, 22))

    @property
    def fill(self):
        return self._fill

    @property
    def border(self):
        return self._border

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(r, self.radius, self.radius)
        if GLASS:
            # 底色：上白下淡蓝的半透玻璃
            col = QLinearGradient(r.topLeft(), r.bottomRight())
            base_tint = QColor(_CURRENT["primary_soft"])
            c0 = QColor(255, 255, 255, 236)
            c1 = QColor(255, 255, 255, 208)
            c2 = QColor(base_tint.red(), base_tint.green(), base_tint.blue(), 196)
            col.setColorAt(0.0, c0)
            col.setColorAt(0.5, c1)
            col.setColorAt(1.0, c2)
            p.fillPath(path, col)

            # 左上角高光（液态玻璃的关键观感）
            gloss = QLinearGradient(r.topLeft(), QPointF(r.center().x(), r.center().y()))
            g0 = QColor(255, 255, 255, 130)
            g1 = QColor(255, 255, 255, 0)
            gloss.setColorAt(0.0, g0)
            gloss.setColorAt(1.0, g1)
            p.fillPath(path, gloss)

            # 白边 + 内描线
            p.setPen(QPen(QColor(255, 255, 255, 235), 1.6))
            p.drawPath(path)
            inner = QPainterPath()
            ir = r.adjusted(2.2, 2.2, -2.2, -2.2)
            inner.addRoundedRect(ir, max(2.0, self.radius - 2.2), max(2.0, self.radius - 2.2))
            p.setPen(QPen(QColor(255, 255, 255, 70), 1))
            p.drawPath(inner)
            p.end()
            return
        p.fillPath(path, self._fill)
        if self._border and self._border.alpha():
            p.setPen(QPen(self._border, 1))
            p.drawPath(path)
        p.end()


class GradientCard(QFrame):
    """首页主卡：白底 + 右上角一层极淡的强调色晕染。"""

    def __init__(self, parent=None, c1="#FFF7FA", c2="#FDF0F5"):
        super().__init__(parent)
        self.c1 = QColor(resolve(c1))
        self.c2 = QColor(resolve(c2))
        self.radius = 16

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, self.radius, self.radius)
        p.fillPath(path, QColor("#FFFFFF"))
        grad = QLinearGradient(rect.topRight(), rect.bottomLeft())
        grad.setColorAt(0, self.c2)
        grad.setColorAt(0.75, self.c1)
        grad.setColorAt(1, QColor("#FFFFFF"))
        p.fillPath(path, grad)
        p.setPen(QPen(QColor(BORDER), 1))
        p.drawPath(path)
        p.end()


class Avatar(QLabel):
    """头像：有皮肤图就画玩家头部，否则画昵称首字母。"""

    def __init__(self, text="S", size=44, parent=None):
        super().__init__(parent)
        self._text = (text or "S")[:1].upper()
        self._pix = None
        self._size = size
        self.setFixedSize(size, size)
        self.setAlignment(Qt.AlignCenter)

    def setText_initial(self, text):
        self._text = (text or "S")[:1].upper()
        self.update()

    def set_pixmap_path(self, path):
        pm = QPixmap(path) if path else QPixmap()
        self._pix = None if pm.isNull() else pm
        self.update()

    def clear_pixmap(self):
        self._pix = None
        self.update()

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect())
        # 正方形头像（只留极小圆角，避免直角太硬）
        r = max(2.0, rect.width() * 0.08)
        circle = QPainterPath()
        circle.addRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), r, r)
        if self._pix is not None:
            p.save()
            p.setClipPath(circle)
            dpr = float(self.devicePixelRatioF() or 1.0)
            w = max(1, int(round(rect.width() * dpr)))
            h = max(1, int(round(rect.height() * dpr)))
            pm = self._pix.scaled(w, h, Qt.KeepAspectRatioByExpanding,
                                  Qt.SmoothTransformation)
            pm.setDevicePixelRatio(dpr)
            # 居中绘制（原实现按左上角贴 2 倍图，等于把脸裁掉了只剩左上角）
            p.drawPixmap(QPointF(rect.center().x() - pm.width() / dpr / 2,
                                 rect.center().y() - pm.height() / dpr / 2), pm)
            p.restore()
            p.setPen(QPen(QColor(PRIMARY_LIGHT), 1.4))
            p.drawRoundedRect(rect.adjusted(1, 1, -1, -1), r, r)
            p.end()
            return
        p.setBrush(QColor(PRIMARY_SOFT))
        p.setPen(QPen(QColor(resolve("#F6D6E3")), 1))
        p.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), r, r)
        p.setPen(QColor(PRIMARY_DARK))
        f = QFont(ui_font_name())
        f.setPixelSize(int(rect.height() * 0.4))
        f.setBold(True)
        p.setFont(f)
        p.drawText(rect, Qt.AlignCenter, self._text)
        p.end()


class Badge(QLabel):
    def __init__(self, text="", kind="pink", parent=None):
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignCenter)
        self.setFixedHeight(20)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.set_kind(kind)

    def set_kind(self, kind):
        styles = {
            "pink": f"background:{PRIMARY_SOFT}; color:{PRIMARY_DARK}; border-radius:6px; padding:0 8px; font-size:11px; font-weight:600;",
            "green": "background:#EAF7EF; color:#2F9E62; border-radius:6px; padding:0 8px; font-size:11px; font-weight:600;",
            "gray": "background:#F3F5F8; color:#78828F; border-radius:6px; padding:0 8px; font-size:11px; font-weight:600;",
            "white": f"background:#FFFFFF; color:{PRIMARY_DARK}; border:1px solid #E9EDF3; border-radius:6px; padding:0 8px; font-size:11px; font-weight:600;",
        }
        self.setStyleSheet(styles.get(kind, styles["pink"]))


class HLine(QFrame):
    def __init__(self, color="#EFF2F7", parent=None):
        super().__init__(parent)
        self.setFixedHeight(1)
        self.setStyleSheet(f"background:{resolve(color)}; border:none;")


def vspace(h=8):
    w = QWidget()
    w.setFixedHeight(h)
    w.setStyleSheet("background: transparent;")
    return w


def hspace(w=8):
    x = QWidget()
    x.setFixedWidth(w)
    x.setStyleSheet("background: transparent;")
    return x


def label(text, obj="", wrap=False):
    lb = QLabel(text)
    if obj:
        lb.setObjectName(obj)
    if wrap:
        lb.setWordWrap(True)
    return lb


def icon_button(name, color=None, size=18, text="", obj="Soft", tip=""):
    btn = QPushButton(text)
    btn.setObjectName(obj)
    btn.setIcon(make_icon(name, color or PRIMARY, size))
    btn.setCursor(Qt.PointingHandCursor)
    if tip:
        btn.setToolTip(tip)
    return btn
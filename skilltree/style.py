"""Small inline glyphs and a shared native Qt palette."""

from functools import lru_cache

from PyQt6.QtCore import QSize, Qt, QRectF
from PyQt6.QtGui import QIcon, QPainter, QPixmap, QColor, QFont
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import QPushButton, QLabel, QToolButton

BLUE = "#305edb"
INK = "#202b41"
MUTED = "#62738a"

PATHS = {
    "logo": '<rect width="24" height="24" rx="6" fill="#315dd7" stroke="none"/>'
            '<path d="M7 6v10q0 2 2 2h6M7 10h7" stroke="white" stroke-width="2"/>'
            '<g fill="white" stroke="none"><circle cx="7" cy="6" r="2.2"/>'
            '<circle cx="16" cy="10" r="2.3"/><circle cx="17" cy="18" r="2.3"/></g>',
    "folder": '<path d="M3 18V6q0-2 2-2h5l2 3h7q2 0 2 2v9q0 2-2 2H5q-2 0-2-2Z" fill="currentColor" fill-opacity=".1"/>',
    "open": '<path d="M3 18V6q0-2 2-2h5l2 3h6q2 0 2 2M3 19l2-8h17l-2 8H3Z"/>',
    "file": '<path d="M14 3H5v18h14V8ZM14 3v6h5M9 13h6M9 17h4"/>',
    "book": '<path d="M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5Q17 3 12 6v14"/>',
    "md": '<rect x="2" y="4" width="20" height="16" rx="3"/><path d="M6 15V9l3 4 3-4v6m5-6v6m-2-2 2 2 2-2"/>',
    "save": '<path d="M4 3h13l4 4v14H3V3ZM8 3v6h8V3M7 21v-8h10v8"/>',
    "newfile": '<path d="M14 3H5v18h9M14 3v6h5ZM14 16h8m-4-4v8"/>',
    "add": '<path d="M5 12h14M12 5v14"/>',
    "search": '<circle cx="10" cy="10" r="6.5"/><path d="m15 15 6 6"/>',
    "refresh": '<path d="M20 10a8 8 0 0 0-14-4L3 9h6M3 9V3m1 11a8 8 0 0 0 14 4l3-3h-6m6 0v6"/>',
    "skill": '<path d="m12 2 9 5v10l-9 5-9-5V7ZM3 7l9 5 9-5M12 12v10M8 4.5l9 5"/>',
    "code": '<path d="M7 7l-5 5 5 5M17 7l5 5-5 5M14 4l-4 16"/>',
    "graph": '<rect x="3" y="9" width="6" height="6" rx="1.5"/><rect x="15" y="3" width="6" height="6" rx="1.5"/>'
             '<rect x="15" y="15" width="6" height="6" rx="1.5"/><path d="M9 12h3V6h3m-3 6v6h3"/>',
    "link": '<path d="m10 13 4-4m-3-2 2-2a4.5 4.5 0 0 1 6 6l-3 3m-3 2-2 2a4.5 4.5 0 0 1-6-6l3-3"/>',
    "out": '<path d="M5 19 19 5M7 5h12v12"/>',
    "in": '<path d="M5 19 19 5M5 7v12h12"/>',
    "check": '<path d="m5 12 5 5L20 6"/>',
    "copy": '<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M4 15H3V3h12v1"/>',
    "deploy": '<path d="m12 16 0-13M6 9l6-6 6 6M4 15v5h16v-5"/>',
    "lock": '<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3m-4 5v2"/>',
    "warn": '<path d="M12 3 2 20h20ZM12 9v4m0 3v.3"/>',
    "collapse": '<path d="m7 5 5 5 5-5M7 19l5-5 5 5"/>',
    "side": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M15 4v16"/>',
    "close": '<path d="M6 6l12 12M6 18 18 6"/>',
    "back": '<path d="M10 5 3 12l7 7M3 12h18"/>',
    "forward": '<path d="m14 5 7 7-7 7M21 12H3"/>',
    "undo": '<path d="M3 4v7h7M3 11a9 9 0 1 1 2 7"/>',
    "more": '<g fill="currentColor"><circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/></g>',
    "item": '<circle cx="12" cy="12" r="3" fill="currentColor"/>',
    "key": '<path d="M9 4H6v5l-3 3 3 3v5h3M15 4h3v5l3 3-3 3v5h-3"/>',
    "active": '<circle cx="12" cy="12" r="5" fill="currentColor"/>',
    "fit": '<path d="M3 9V3h6M15 3h6v6m0 6v6h-6M9 21H3v-6"/>',
    "minus": '<path d="M5 12h14"/>',
    "target": '<circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="2"/><path d="M12 2v3m0 14v3M2 12h3m14 0h3"/>',
}


@lru_cache(None)
def icon(name, color=MUTED):
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    if name in PATHS:
        body = PATHS[name].replace("currentColor", color)
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" '
               f'fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" '
               f'stroke-linejoin="round">{body}</svg>')
        QSvgRenderer(svg.encode()).render(painter)
    else:
        painter.setPen(QColor(color))
        f = QFont("Consolas")
        f.setBold(True)
        f.setPixelSize(41 if len(name) > 1 else 48)
        painter.setFont(f)
        painter.drawText(QRectF(0, 0, 64, 64), Qt.AlignmentFlag.AlignCenter, name)
    painter.end()
    return QIcon(pix)


def symbol_icon(kind, broken=False):
    if kind.startswith("h") and len(kind) == 2:
        return icon(kind.upper(), "#536eaf")
    if kind in ("mention", "link"):
        return icon("link", "#b56321" if broken else "#098777")
    if kind in ("class", "def"):
        return icon("C" if kind == "class" else "ƒ", "#8849b1")
    return icon("key" if kind in ("yaml", "key") else kind, "#808ea2")


def file_icon(name):
    ext = name.rsplit(".", 1)[-1].lower()
    if ext in ("md", "markdown", "mdx"):
        return icon("md", BLUE)
    if ext in ("py", "js", "ts", "ps1", "sh", "mjs", "tsx", "jsx"):
        return icon("code", "#8055ad")
    if ext in ("toml", "json", "yaml", "yml"):
        return icon("key", "#ac6926")
    return icon("file")


def button(text, glyph="", role="", tip=""):
    b = QPushButton(" " + text if text and glyph else text)
    b.setObjectName(role)
    if glyph:
        b.setIcon(icon(glyph, "#ffffff" if role == "primary" else BLUE if role == "accent" else MUTED))
        b.setIconSize(QSize(17, 17))
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if tip:
        b.setToolTip(tip)
    return b


def tool(name, tip):
    b = QToolButton()
    b.setIcon(icon(name))
    b.setIconSize(QSize(17, 17))
    b.setToolTip(tip)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setFixedSize(28, 28)
    return b


def label(text, role=""):
    w = QLabel(text)
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setObjectName(role)
    return w


QSS = """
QMainWindow, QDialog, QWidget#base { background: white; }
QWidget { color:#26364d; font-size:13px; }
QToolTip { background:#223049; color:white; border:none; padding:5px; }
QFrame#header, QFrame#bar { background:white; border:0; border-bottom:1px solid #dfe5ef; }
QFrame#status { background:#f7f9fc; border:0; border-top:1px solid #dfe5ef; }
QFrame#sidebar { background:#f6f8fc; border:0; }
QFrame#segment { background:#eff3f9; border-radius:7px; }
QLabel#brand { color:#162640; font-family:'Segoe UI'; font-size:20px; font-weight:700; }
QLabel#title { color:#192c46; font-weight:600; font-size:14px; }
QLabel#sub { color:#667690; font-size:12px; }
QLabel#pill { color:#355bb8; background:#e9effd; font-size:12px; padding:3px 7px; border-radius:5px; }
QLabel#tag { color:#557089; background:#edf2f7; font-size:12px; padding:3px 7px; border-radius:5px; }
QLabel#ok { color:#11765e; font-size:12px; }
QLabel#alert { color:#af5a1a; font-size:12px; }
QFrame#rule { background:#dfe5ef; }
QPushButton, QToolButton { border:1px solid transparent; border-radius:6px; padding:6px 11px;
    color:#394c68; font-weight:500; background:transparent; }
QToolButton { padding:0; }
QPushButton:hover, QToolButton:hover, QToolButton:checked { background:#eaf0fa; color:#16499d; }
QPushButton:pressed, QToolButton:pressed { background:#dce5f5; }
QPushButton#border, QDialog QPushButton { border:1px solid #d9e0eb; background:#fff; }
QPushButton#border:hover, QDialog QPushButton:hover { border-color:#9eb4d6; background:#f6f9ff; }
QPushButton#primary { background:#305edb; color:white; border-color:#305edb; font-weight:600; }
QPushButton#primary:hover { background:#224ebf; }
QPushButton#accent { color:#2556ce; background:#eef3ff; border:1px solid #dce6fd; }
QPushButton#accent:hover { background:#dae7ff; }
QPushButton#tab { padding:4px 10px; font-size:12px; color:#657690; border-radius:5px; }
QPushButton#tab:checked { color:#2355c6; background:white; border-color:#dce3ee; font-weight:600; }
QPushButton:disabled, QToolButton:disabled, QPushButton#border:disabled { color:#94a3b8; }
QLineEdit, QComboBox { background:white; border:1px solid #d9e0eb; border-radius:6px; padding:6px 8px; }
QLineEdit:focus, QComboBox:focus { border-color:#6b94e6; }
QTreeWidget, QListWidget { outline:0; border:none; background:transparent; padding:0; }
QTreeWidget { show-decoration-selected:0; selection-background-color:#dde8ff; }
QTreeWidget::item, QListWidget::item { padding:4px 3px; min-height:20px; border-radius:5px; }
QTreeWidget::item:hover, QListWidget::item:hover { background:#e9eef7; }
QTreeWidget::item:selected, QListWidget::item:selected { background:#dde8ff; color:#1748bb; }
QTreeWidget::branch:selected { background:transparent; }
QPlainTextEdit, QTextBrowser, QTextEdit, QGraphicsView { background:white; border:0; selection-background-color:#c9dcff; selection-color:#132d55; }
QSplitter::handle { background:#dee5ef; }
QScrollBar:vertical { background:transparent; width:11px; margin:1px; }
QScrollBar:horizontal { background:transparent; height:11px; margin:1px; }
QScrollBar::handle { background:#c7d1e0; border:2px solid transparent; border-radius:4px; min-height:26px; min-width:26px; }
QScrollBar::handle:hover { background:#9dacc3; }
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page { width:0; height:0; background:none; }
QMenu { background:white; border:1px solid #d9e1ec; padding:5px; }
QMenu::item { padding:7px 24px 7px 10px; border-radius:4px; }
QMenu::item:selected { background:#edf3ff; }
QMenu::separator { height:1px; background:#dce3ee; margin:4px; }
"""

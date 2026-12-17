"""Line-numbered source editor and a local-only Markdown reading view."""

import html
import re
from pathlib import Path

from markdown_it import MarkdownIt
from PyQt6.QtCore import Qt, QRect, QUrl, pyqtSignal
from PyQt6.QtGui import (QColor, QFont, QPainter, QTextCharFormat, QSyntaxHighlighter,
                         QTextFormat, QTextCursor)
from PyQt6.QtWidgets import QPlainTextEdit, QTextEdit, QWidget, QTextBrowser

from .style import BLUE


def _format(color, bold=False, background=None):
    fmt = QTextCharFormat()
    fmt.setForeground(QColor(color))
    if bold:
        fmt.setFontWeight(QFont.Weight.DemiBold)
    if background:
        fmt.setBackground(QColor(background))
    return fmt


FORMATS = {
    "head": _format("#204b9b", True),
    "key": _format("#7b409d", True),
    "punct": _format("#8895a8"),
    "literal": _format("#0a766b"),
    "link": _format("#245bd1"),
    "comment": _format("#6c819a"),
    "code": _format("#7043a5", False, "#f5f2fc"),
    "number": _format("#a2591d"),
}
MD_RULES = [
    (r"^\s*#{1,6}\s+.*", "head"),
    (r"^\s*(?:>\s|[-+*]\s|\d+[.)]\s)", "key"),
    (r"\*\*[^*\n]+\*\*", "head"),
    (r"\[[^\]]+\](?=\()", "link"),
    (r"(?<=\]\()[^)]+(?=\))", "literal"),
    (r"`[^`]+`", "code"),
]
CODE_RULES = [
    (r"\b(?:def|class|return|async|await|import|from|as|if|else|elif|in|not|is|and|or|for|with|try|raise|except|finally|while|pass|break|continue|yield|lambda|function|const|let|var|export|true|false|null|None|True|False)\b", "key"),
    (r"\b\w+(?=\()", "link"),
    (r"\b\d+\.?\d*\b", "number"),
    (r"""(?:'[^']*'|"[^"]*")""", "literal"),
    (r"(?:#|//).*", "comment"),
]


class Highlighter(QSyntaxHighlighter):
    ext = ""

    def highlightBlock(self, text):
        if len(text) > 8000:
            return
        previous = self.previousBlockState()
        self.setCurrentBlockState(0)
        md = self.ext in (".md", ".mdx", ".markdown")
        if md and ((self.currentBlock().blockNumber() == 0 and text.rstrip() == "---") or previous == 1):
            if text.rstrip() in ("---", "..."):
                self.setCurrentBlockState(0 if previous == 1 else 1)
                self.setFormat(0, len(text), FORMATS["punct"])
                return
            self.setCurrentBlockState(1)
            self.setFormat(0, len(text.encode("utf-16-le")) // 2, FORMATS["literal"])
            rules = [(r"^[\w-]+:", "key")]
        elif md and (previous in (2, 3) or re.match(r"^\s*(?:```|~~~)", text)):
            start = 2 if text.lstrip().startswith("```") else 3
            if previous in (2, 3):
                ends = text.strip().startswith("```" if previous == 2 else "~~~")
                self.setCurrentBlockState(0 if ends else previous)
            else:
                self.setCurrentBlockState(start)
            self.setFormat(0, len(text.encode("utf-16-le")) // 2, FORMATS["code"])
            return
        else:
            rules = MD_RULES if md else CODE_RULES
        # Qt positions are in UTF-16 code units, including after emoji.
        offsets = [0]
        for char in text:
            offsets.append(offsets[-1] + (2 if ord(char) > 65535 else 1))
        for pattern, kind in rules:
            for match in re.finditer(pattern, text):
                a, b = offsets[match.start()], offsets[match.end()]
                self.setFormat(a, b - a, FORMATS[kind])


class Gutter(QWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor

    def paintEvent(self, event):
        e = self.editor
        painter = QPainter(self)
        painter.fillRect(event.rect(), QColor("#fbfcff"))
        painter.setPen(QColor("#eef1f6"))
        painter.drawLine(self.width() - 1, 0, self.width() - 1, self.height())
        font = e.font()
        font.setPixelSize(max(11, font.pixelSize() - 2))
        painter.setFont(font)
        block = e.firstVisibleBlock()
        current = e.textCursor().blockNumber()
        while block.isValid():
            y = round(e.blockBoundingGeometry(block).translated(e.contentOffset()).top())
            if y > event.rect().bottom():
                break
            if block.isVisible():
                painter.setPen(QColor(BLUE if current == block.blockNumber() else "#93a1b8"))
                painter.drawText(QRect(0, y, self.width() - 12, e.fontMetrics().height()),
                                 Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                                 str(block.blockNumber() + 1))
            block = block.next()


class SourceEditor(QPlainTextEdit):
    follow = pyqtSignal(int, str)

    def __init__(self):
        super().__init__()
        self.setObjectName("source")
        self.setStyleSheet("QPlainTextEdit#source {font-family:'Cascadia Mono','Consolas','Microsoft YaHei UI'; font-size:15px; color:#24354d;}")
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.document().setDocumentMargin(13)
        self.gutter = Gutter(self)
        self.highlighter = Highlighter(self.document())
        self.updateRequest.connect(self.update_gutter)
        self.blockCountChanged.connect(self.resize_gutter)
        self.cursorPositionChanged.connect(self.highlight_line)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * 4)
        self.resize_gutter()

    def resize_gutter(self):
        width = 28 + max(2, len(str(self.blockCount()))) * self.fontMetrics().horizontalAdvance("9")
        self.setViewportMargins(width, 0, 0, 0)
        self.gutter.setGeometry(0, 0, width, self.height())

    def update_gutter(self, rect, dy):
        if dy:
            self.gutter.scroll(0, dy)
        else:
            self.gutter.update(0, rect.y(), self.gutter.width(), rect.height())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.resize_gutter()

    def highlight_line(self):
        line = QTextEdit.ExtraSelection()
        line.format.setBackground(QColor("#f1f6ff"))
        line.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
        line.cursor = self.textCursor()
        line.cursor.clearSelection()
        self.setExtraSelections([line])
        self.gutter.update()

    def load(self, name, text, readonly):
        self.highlighter.ext = Path(name).suffix.lower()
        self.setReadOnly(readonly)
        self.setPlainText(text)
        self.document().setModified(False)
        self.highlight_line()

    def jump(self, line):
        block = self.document().findBlockByNumber(max(0, min(self.blockCount(), line) - 1))
        self.setTextCursor(QTextCursor(block))
        self.centerCursor()
        self.highlight_line()

    def mousePressEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier and event.button() == Qt.MouseButton.LeftButton:
            cursor = self.cursorForPosition(event.pos())
            text = cursor.block().text()
            pos = len(text.encode("utf-16-le")[:cursor.positionInBlock() * 2].decode("utf-16-le", "ignore"))
            for m in re.finditer(r"\[[^\]]*\]\(([^)]+)\)|`([^`]+)`", text):
                if m.start() <= pos < m.end():
                    self.follow.emit(cursor.blockNumber() + 1, m[1] or m[2])
                    return
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        if not self.isReadOnly() and event.key() == Qt.Key.Key_Tab and not event.modifiers():
            self.insertPlainText("    ")
            return
        super().keyPressEvent(event)


class Preview(QTextBrowser):
    navigate = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.setOpenLinks(False)
        self.setOpenExternalLinks(False)
        self.anchorClicked.connect(lambda url: self.navigate.emit(QUrl.fromPercentEncoding(url.toEncoded())))
        self.document().setDocumentMargin(24)
        self.document().setDefaultStyleSheet("""
            body { color:#233653; font-size:15px; line-height:146%; }
            h1, h2, h3, h4 { color:#152943; margin-top:18px; margin-bottom:8px; }
            h1 { font-size:26px; } h2 { font-size:20px; } h3 { font-size:16px; }
            a { color:#2857c7; } code, pre { color:#6b3996; background:#f5f2fa; font-family:Consolas; }
            pre { padding:10px; } li { margin-bottom:5px; }
        """)

    def loadResource(self, resource_type, name):
        # An untrusted Markdown document cannot read local or remote resources.
        return None

    def render_source(self, path, text, outline):
        if Path(path).suffix.lower() in (".md", ".markdown", ".mdx"):
            md = MarkdownIt("commonmark", {"html": False}).enable("table")
            md.renderer.rules["image"] = lambda tokens, i, *_: html.escape("[图片] " + tokens[i].content)
            body = md.render("\n".join(text.splitlines()[outline.body_line - 1:]))
        else:
            body = "<pre>" + html.escape(text) + "</pre>"
        self.setHtml("<html><body>" + body + "</body></html>")

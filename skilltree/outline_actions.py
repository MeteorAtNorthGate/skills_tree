"""Commands exposed from the Markdown outline and its toolbar menu."""

from pathlib import PurePosixPath

from PyQt6.QtGui import QTextCursor
from PyQt6.QtWidgets import QMenu, QInputDialog, QDialog, QFormLayout, QLineEdit, QComboBox

from .actions import guarded
from .navigation import col, row
from .style import button, label, icon
from .sections import edit_section, current_section, reference_text, sections, siblings


class AddLink(QDialog):
    def __init__(self, w):
        super().__init__(w)
        self.setWindowTitle("插入文件引用")
        self.setMinimumWidth(470)
        box = col(self, 20, 14)
        box.addWidget(label("为这个章节添加引用", "title"))
        form = QFormLayout()
        self.files = QComboBox()
        self.files.addItems(sorted(p for p in w.skill.files if p != w.rel))
        self.name = QLineEdit()
        self.name.setPlaceholderText("留空时使用文件名")
        self.when = QLineEdit()
        self.when.setPlaceholderText("例如：仅在安装失败时，阅读")
        form.addRow("目标文件", self.files)
        form.addRow("链接文字", self.name)
        form.addRow("读取条件", self.when)
        box.addLayout(form)
        ok, cancel = button("插入", role="primary"), button("取消", role="border")
        ok.clicked.connect(self.accept)
        cancel.clicked.connect(self.reject)
        box.addLayout(row(None, cancel, ok))

    def value(self, rel):
        return reference_text(rel, self.files.currentText(), self.when.text(), self.name.text())


def available(w):
    return bool(not w.busy and w.skill and w.loaded and w.skill.editable
                and PurePosixPath(w.rel).suffix.lower() in (".md", ".mdx", ".markdown"))


@guarded
def run(w, action, line=None, value=None):
    if not available(w):
        return
    w.flush()
    line = line or w.here()[2]
    text = w.editor.toPlainText()
    selected = current_section(sections(text, w.rel), line)
    if not selected:
        w.notify("请先选中 Markdown 章节。")
        return
    if value is None:
        if action == "reference":
            if len(w.skill.files) < 2:
                w.notify("请先新建要引用的文件。")
                return
            dialog = AddLink(w)
            if not dialog.exec():
                return
            value = dialog.value(w.rel)
        elif action in ("child", "rename"):
            title = "添加子章节" if action == "child" else "重命名章节"
            value, ok = QInputDialog.getText(w, title, "标题", text=selected.title if action == "rename" else "")
            if not ok:
                return
    updated, focus = edit_section(text, w.rel, line, action, value or "")
    if updated == text:
        return
    w.switch_view(0)
    cursor = w.editor.textCursor()
    cursor.beginEditBlock()
    cursor.select(QTextCursor.SelectionType.Document)
    cursor.insertText(updated)
    cursor.endEditBlock()
    w.flush()
    w.editor.jump(focus)
    w.nav.reveal(w.skill, w.rel, focus, expand=True)
    w.editor.setFocus()


def menu(w, line, global_pos):
    if not available(w):
        return
    w.flush()
    items = sections(w.editor.toPlainText(), w.rel)
    selected = current_section(items, line)
    if not selected and items:
        selected = items[0]
        line = selected.first
    if not selected:
        w.notify("先在源码里输入一个 # 标题，即可操作章节。")
        return
    previous, following = siblings(items, selected)
    popup = QMenu(w)
    popup.addSection("H" + str(selected.level) + "    " + selected.title[:36])
    for name, action, glyph, enabled in [
        ("重命名章节    F2", "rename", "H", True),
        ("添加子章节", "child", "add", selected.level < 6),
        ("插入文件引用…", "reference", "link", len(w.skill.files) > 1),
        ("上移章节    Alt+↑", "up", "H", bool(previous)),
        ("下移章节    Alt+↓", "down", "H", bool(following)),
    ]:
        item = popup.addAction(icon(glyph), name)
        item.setData(action)
        item.setEnabled(enabled)
    if choice := popup.exec(global_pos):
        run(w, choice.data(), line)
    popup.deleteLater()

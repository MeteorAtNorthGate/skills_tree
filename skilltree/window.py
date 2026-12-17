"""Desktop session. Only the opened workspace is editable."""

from pathlib import Path

from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QShortcut, QKeySequence, QTextDocument
from PyQt6.QtWidgets import (QMainWindow, QFrame, QDialog, QWidget, QStackedWidget, QSplitter,
                             QLineEdit, QFormLayout, QFileDialog, QMessageBox, QInputDialog,
                             QButtonGroup, QSizePolicy)

from .editor import SourceEditor, Preview
from .graph import Graph
from .structure import Structure
from .library import (SOURCES, Layout, Catalog, Problem, TextFile, scan, parse, atomic_write,
                      new_skill, new_file, under)
from .merge import inspect_updates
from .navigation import Navigator, Inspector, row, col
from .style import icon, button, label, tool
from . import actions, outline_actions


class ScanThread(QThread):
    ready = pyqtSignal(object)

    def __init__(self, layout, parent):
        super().__init__(parent)
        self.layout = layout

    def run(self):
        try:
            result = scan(self.layout, self.isInterruptionRequested)
            if not self.isInterruptionRequested():
                inspect_updates(self.layout, result)
        except Exception as exc:
            result = Catalog(errors=[str(exc)])
        if not self.isInterruptionRequested():
            self.ready.emit(result)


class NewSkill(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("新建技能")
        self.setMinimumWidth(455)
        box = col(self, 22, 14)
        box.addWidget(label("在工作区创建技能", "title"))
        form = QFormLayout()
        self.name = QLineEdit()
        self.name.setPlaceholderText("例如 review-python-changes")
        self.description = QLineEdit()
        self.description.setPlaceholderText("说明适用场景，帮助模型选择技能")
        form.addRow("名称", self.name)
        form.addRow("说明", self.description)
        box.addLayout(form)
        self.hint = label("", "sub")
        self.hint.setWordWrap(True)
        box.addWidget(self.hint)
        cancel = button("取消", role="border")
        create = button("创建", role="primary")
        create.setDefault(True)
        create.clicked.connect(self.accept)
        cancel.clicked.connect(self.reject)
        box.addLayout(row(None, cancel, create))
        self.name.textChanged.connect(self.update_hint)
        self.update_hint()

    def update_hint(self):
        self.hint.setText(str(self.parent().layout_info.workspace / "skills" /
                              (self.name.text() or "…") / "SKILL.md"))


def bar(height, role="bar"):
    widget = QFrame()
    widget.setObjectName(role)
    widget.setFixedHeight(height)
    return widget


def shrink(w):
    w.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    policy = w.sizePolicy()
    policy.setHorizontalStretch(1)
    w.setSizePolicy(policy)
    return w


class Window(QMainWindow):
    def __init__(self, layout: Layout, start=True):
        super().__init__()
        self.layout_info = layout
        self.setWindowIcon(icon("logo"))
        self.setWindowTitle("SkillTree")
        self.resize(1380, 880)
        self.setMinimumSize(870, 560)
        self.catalog = Catalog()
        self.skill, self.rel, self.loaded = None, "", None
        self.scanner = None
        self.loading = False
        self.busy = False
        self.history, self.future = [], []
        self.side_pref = None
        self.parse_timer = QTimer(self)
        self.parse_timer.setSingleShot(True)
        self.parse_timer.setInterval(280)
        self.parse_timer.timeout.connect(self.reparse)
        self.note_timer = QTimer(self)
        self.note_timer.setSingleShot(True)
        self.note_timer.timeout.connect(self.show_status)
        self.body = QWidget()
        self.body.setObjectName("base")
        self.setCentralWidget(self.body)
        body = col(self.body)
        body.addWidget(self.make_header())
        self.split = QSplitter()
        self.split.setHandleWidth(1)
        self.nav = Navigator()
        self.nav.go.connect(self.from_tree)
        self.nav.follow.connect(self.follow)
        self.nav.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.nav.tree.customContextMenuRequested.connect(self.tree_menu)
        self.split.addWidget(self.nav)
        self.split.addWidget(self.make_main())
        self.split.setCollapsible(0, False)
        self.split.setCollapsible(1, False)
        self.split.setStretchFactor(0, 0)
        self.split.setStretchFactor(1, 1)
        self.split.setSizes([337, 1042])
        body.addWidget(self.split, 1)
        body.addWidget(self.make_status())
        self.shortcuts()
        self.empty("正在扫描技能…")
        if start:
            QTimer.singleShot(0, self.rescan)

    def make_header(self):
        header = bar(62, "header")
        mark = label("")
        mark.setPixmap(icon("logo").pixmap(31, 31))
        sep = QFrame()
        sep.setObjectName("rule")
        sep.setFixedSize(1, 22)
        self.folder_btn = button("", "open", tip="切换工作区  Ctrl+O")
        self.folder_btn.clicked.connect(self.choose)
        self.refresh_btn = button("重新扫描", "refresh", "border", "重新扫描  F5")
        self.refresh_btn.clicked.connect(lambda: self.rescan())
        self.create_btn = button("新建技能", "add", "primary", "在工作区新建技能  Ctrl+N")
        self.create_btn.clicked.connect(self.create_skill)
        brand = label("SkillTree", "brand")
        header.setLayout(row(mark, brand, sep, self.folder_btn, None,
                             self.refresh_btn, self.create_btn, margin=18, gap=10))
        return header

    def make_main(self):
        panel = QWidget()
        box = col(panel)
        self.toolbar = bar(54)
        self.back = tool("back", "后退  Alt+←")
        self.forward = tool("forward", "前进  Alt+→")
        self.back.clicked.connect(lambda: self.travel(False))
        self.forward.clicked.connect(lambda: self.travel(True))
        self.crumb = shrink(label("", "title"))
        self.badge = label("", "tag")
        self.badge.setFixedHeight(25)
        self.add_btn = tool("newfile", "新建文件  Ctrl+Shift+N")
        self.add_btn.clicked.connect(self.create_file)
        self.save_btn = button("保存", "save", "border", "保存到工作区  Ctrl+S")
        self.save_btn.clicked.connect(self.save)
        self.copy_btn = button("复制到工作区", "copy", "accent")
        self.copy_btn.clicked.connect(self.copy_skill)
        self.merge_btn = button("合并更新", "refresh", "border")
        self.merge_btn.clicked.connect(lambda: actions.merge(self))
        self.publish_btn = button("注入", "deploy", "accent", "预览并注入到 Codex 个人技能目录")
        self.publish_btn.clicked.connect(self.publish)
        self.more = tool("more", "技能操作")
        self.more.clicked.connect(self.menu)
        self.toolbar.setLayout(row(self.back, self.forward, self.crumb, self.badge, self.add_btn,
                                   self.save_btn, self.copy_btn, self.merge_btn, self.publish_btn, self.more, margin=11))
        box.addWidget(self.toolbar)
        self.tabs_bar = bar(49)
        self.buttons = QButtonGroup(self)
        segment = QFrame()
        segment.setObjectName("segment")
        segment.setFixedHeight(35)
        tabs = []
        for i, (title, glyph) in enumerate([("源码", "code"), ("阅读", "book"), ("引用图", "link"), ("结构树", "graph")]):
            b = button(title, glyph, "tab")
            b.setCheckable(True)
            self.buttons.addButton(b, i)
            tabs.append(b)
        tabs[0].setChecked(True)
        self.buttons.idClicked.connect(self.switch_view)
        segments = row(*tabs, gap=2)
        segments.setContentsMargins(3, 3, 3, 3)
        segment.setLayout(segments)
        self.filename = shrink(label("", "sub"))
        self.section_btn = button("章节", "H", tip="重命名、插入引用或移动章节；也可右击树中标题")
        self.section_btn.clicked.connect(lambda: outline_actions.menu(
            self, self.here()[2], self.section_btn.mapToGlobal(self.section_btn.rect().bottomLeft())))
        self.find_btn = tool("search", "文件内查找  Ctrl+F")
        self.find_btn.clicked.connect(self.show_find)
        self.locate_btn = tool("target", "在树中定位当前文件")
        self.locate_btn.clicked.connect(self.locate)
        self.side_btn = tool("side", "切换引用面板  Ctrl+I")
        self.side_btn.setCheckable(True)
        self.side_btn.setChecked(True)
        self.side_btn.clicked.connect(self.toggle_side)
        self.tabs_bar.setLayout(row(segment, self.filename, self.section_btn, self.find_btn, self.locate_btn,
                                     self.side_btn, margin=14, gap=9))
        box.addWidget(self.tabs_bar)
        self.find_bar = bar(46)
        self.query = QLineEdit()
        self.query.setPlaceholderText("查找当前文件")
        self.query.returnPressed.connect(self.find_next)
        self.found = label("", "sub")
        next_btn = button("下一个")
        next_btn.clicked.connect(self.find_next)
        prev_btn = button("上一个")
        prev_btn.clicked.connect(lambda: self.find_next(True))
        close = tool("close", "结束查找  Esc")
        close.clicked.connect(self.close_find)
        self.find_bar.setLayout(row(self.query, self.found, prev_btn, next_btn, close, margin=12))
        self.find_bar.hide()
        box.addWidget(self.find_bar)
        self.inner = QSplitter()
        self.inner.setHandleWidth(1)
        self.stack = QStackedWidget()
        self.editor = SourceEditor()
        self.editor.follow.connect(self.follow_here)
        self.editor.textChanged.connect(self.changed)
        self.editor.cursorPositionChanged.connect(self.cursor_moved)
        self.preview = Preview()
        self.preview.navigate.connect(self.open_link)
        self.graph = Graph()
        self.graph.navigate.connect(lambda p: self.open_file(self.skill, p))
        self.structure = Structure()
        self.structure.navigate.connect(lambda line: self.open_file(self.skill, self.rel, line))
        self.structure.link.connect(self.open_link)
        self.blank = label("", "sub")
        self.blank.setWordWrap(True)
        self.blank.setMargin(36)
        self.blank.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for view in (self.editor, self.preview, self.graph, self.structure, self.blank):
            self.stack.addWidget(view)
        self.inspector = Inspector()
        self.inspector.go.connect(lambda p, line: self.open_file(self.skill, p, line))
        self.inner.addWidget(self.stack)
        self.inner.addWidget(self.inspector)
        self.inner.setStretchFactor(0, 1)
        self.inner.setStretchFactor(1, 0)
        self.inner.setCollapsible(0, False)
        self.inner.setCollapsible(1, False)
        self.inner.setSizes([765, 234])
        box.addWidget(self.inner, 1)
        return panel

    def make_status(self):
        status = bar(32, "status")
        self.note = shrink(label("", "sub"))
        self.position = label("", "sub")
        self.encoding = label("", "sub")
        self.error_btn = button("扫描提示", "warn")
        self.error_btn.hide()
        self.error_btn.clicked.connect(self.scan_errors)
        status.setLayout(row(self.note, self.error_btn, self.encoding, self.position, margin=16, gap=18))
        return status

    def shortcuts(self):
        for key, slot in [
            ("Ctrl+S", self.save), ("Ctrl+O", self.choose), ("F5", self.rescan),
            ("Ctrl+N", self.create_skill), ("Ctrl+Shift+N", self.create_file),
            ("Ctrl+P", self.search), ("Ctrl+F", self.show_find), ("Esc", self.close_find),
            ("Ctrl+G", self.goto), ("Alt+Left", lambda: self.travel(False)),
            ("Alt+Right", lambda: self.travel(True)), ("Ctrl+I", self.toggle_side),
            ("Ctrl+1", lambda: self.switch_view(0)), ("Ctrl+2", lambda: self.switch_view(1)),
            ("Ctrl+3", lambda: self.switch_view(2)),
            ("Ctrl+4", lambda: self.switch_view(3)),
            ("F2", lambda: outline_actions.run(self, "rename")),
            ("Alt+Up", lambda: outline_actions.run(self, "up")),
            ("Alt+Down", lambda: outline_actions.run(self, "down")),
        ]:
            QShortcut(QKeySequence(key), self).activated.connect(slot)

    def empty(self, message):
        self.skill, self.rel, self.loaded = None, "", None
        self.blank.setText(message)
        self.stack.setCurrentIndex(4)
        self.toolbar.hide()
        self.tabs_bar.hide()
        self.inspector.hide()
        self.close_find()
        self.position.clear()
        self.encoding.clear()

    def notify(self, message):
        self.note.setText(message)
        self.note_timer.start(4800)

    def show_status(self):
        if self.busy:
            self.note.setText("正在扫描技能和文件结构…")
        else:
            skills = self.catalog.skills
            files = sum(len(s.files) for s in skills)
            self.note.setText(f"{len(skills)} 个技能    ·    {files} 个文件    ·    {self.layout_info.workspace}")
            self.note.setToolTip(str(self.layout_info.workspace))

    def warning(self, exc):
        QMessageBox.warning(self, "SkillTree", str(exc))

    def choose(self):
        if self.busy or not self.confirm():
            return
        path = QFileDialog.getExistingDirectory(self, "选择工作区", str(self.layout_info.workspace))
        if path:
            old = self.layout_info
            self.layout_info = Layout(Path(path).resolve(), old.codex, old.user)
            self.rescan(prefer=(None, "", 1))

    def rescan(self, prefer=None, feedback=""):
        if self.busy or not self.confirm():
            return
        self.folder_btn.setText(self.layout_info.workspace.name or str(self.layout_info.workspace))
        self.folder_btn.setToolTip(f"切换工作区   Ctrl+O\n{self.layout_info.workspace}")
        self.prefer = prefer or self.here()
        self.feedback = feedback
        self.history.clear()
        self.future.clear()
        self.busy = True
        self.body.setEnabled(False)
        self.show_status()
        self.scanner = ScanThread(self.layout_info, self)
        self.scanner.ready.connect(self.loaded_catalog)
        self.scanner.finished.connect(self.scanner.deleteLater)
        self.scanner.start()

    def loaded_catalog(self, catalog):
        self.busy = False
        self.scanner = None
        self.body.setEnabled(True)
        self.catalog = catalog
        self.nav.search.clear()
        self.nav.load(catalog)
        self.error_btn.setVisible(bool(catalog.errors))
        self.show_status()
        self.empty("没有发现 SKILL.md\n\n切换工作区，或用 Ctrl+N 创建第一个技能。")
        if catalog.skills:
            root, rel, line = self.prefer
            target = (catalog.find(root) or next((s for s in catalog.skills if s.editable), None)
                      or next((s for s in catalog.skills if s.name == "skill-creator"), catalog.skills[0]))
            if not self.open_file(target, rel if root == target.root and rel in target.files else "SKILL.md",
                                  line if root == target.root else 1, record=False):
                self.empty("无法打开技能入口，请在左侧选择其他文件。")
        if self.feedback:
            self.notify(self.feedback)

    def scan_errors(self):
        QMessageBox.information(self, "扫描提示", "\n".join(self.catalog.errors[:30]))

    def here(self):
        return (self.skill.root if self.skill else None, self.rel, self.editor.textCursor().blockNumber() + 1)

    def travel(self, forward):
        src, dst = (self.future, self.history) if forward else (self.history, self.future)
        if self.busy or not src:
            return
        prev = self.here()
        root, rel, line = src[-1]
        if self.open_file(self.catalog.find(root), rel, line, record=False):
            src.pop()
            dst.append(prev)
            self.update_controls()

    def from_tree(self, skill, rel, line):
        if not self.open_file(skill, rel, line, tree=True):
            self.locate()

    def tree_menu(self, pos):
        node = self.nav.tree.itemAt(pos)
        if not node or not node.skill:
            return
        line = node.sym.line if node.sym else 1
        heading = node.sym and node.sym.kind.startswith("h")
        if self.open_file(node.skill, node.rel or "SKILL.md", line, tree=True):
            if heading and outline_actions.available(self):
                outline_actions.menu(self, line, self.nav.tree.viewport().mapToGlobal(pos))
            else:
                actions.show_menu(self, self.nav.tree.viewport().mapToGlobal(pos))

    def open_file(self, skill, rel, line=1, record=True, tree=False):
        if self.busy or not skill or rel not in skill.files:
            return False
        same = self.skill is skill and self.rel == rel
        previous = self.here()
        if not same:
            if not self.confirm():
                return False
            try:
                path = under(skill.root, rel)
                data = None if rel in skill.notices else TextFile.load(path)
            except (OSError, Problem, RuntimeError) as exc:
                self.warning(exc)
                return False
            self.parse_timer.stop()
            self.loading = True
            self.skill, self.rel, self.loaded = skill, rel, data
            self.editor.load(rel, data.text if data else "", not skill.editable or not data)
            self.loading = False
            self.close_find()
            self.toolbar.show()
            self.tabs_bar.show()
            if data:
                fresh = parse(rel, data.text)
                if fresh != skill.files[rel]:
                    skill.files[rel] = fresh
                    self.nav.update_file(skill, rel)
            self.inspector.refresh(skill, rel)
        if record and previous[0] and previous != (skill.root, rel, line):
            self.history.append(previous)
            self.history = self.history[-150:]
            self.future.clear()
        if self.loaded:
            self.switch_view(0)
            self.editor.jump(line)
        else:
            self.blank.setText(f"{rel}\n\n{skill.notices.get(rel, '无法读取')}\n\n{skill.root / rel}")
            self.stack.setCurrentIndex(4)
            self.side_visibility()
        if not tree:
            self.nav.reveal(skill, rel, line, expand=True)
        self.update_controls()
        self.cursor_moved()
        return True

    def locate(self):
        if self.skill and not self.busy:
            self.nav.reveal(self.skill, self.rel, self.here()[2], expand=True)

    def follow(self, skill, rel, sym):
        if target := skill.resolve(rel, sym.href):
            self.open_file(skill, *target)
        else:
            self.notify("未找到本地引用 · " + sym.href)

    def follow_here(self, line, text):
        if self.skill:
            self.flush()
            for sym in self.skill.files[self.rel].links:
                if sym.line == line and (sym.href in text or len(self.skill.files[self.rel].links) == 1):
                    self.follow(self.skill, self.rel, sym)
                    return

    def open_link(self, href):
        if self.skill:
            target = self.skill.resolve(self.rel, href)
            if target:
                self.open_file(self.skill, *target)
            else:
                self.notify("只打开技能内已索引的本地文件 · " + href)

    def switch_view(self, index):
        if not self.skill or self.busy or (index != 2 and not self.loaded):
            return
        self.flush()
        self.stack.setCurrentIndex(index)
        self.buttons.button(index).setChecked(True)
        if index != 0:
            self.close_find()
        self.side_visibility()
        if index == 1:
            self.preview.render_source(self.rel, self.editor.toPlainText(), self.skill.files[self.rel])
        if index == 2:
            self.graph.render_skill(self.skill, self.rel)
        if index == 3:
            self.structure.render_outline(self.skill, self.rel)

    def toggle_side(self):
        self.side_pref = not self.inspector.isVisible()
        self.side_visibility()

    def side_visibility(self):
        want = self.side_pref if self.side_pref is not None else self.width() >= 1120
        visible = bool(self.skill and want and self.stack.currentIndex() not in (2, 3))
        self.inspector.setVisible(visible)
        self.side_btn.setChecked(visible)
        self.side_btn.setEnabled(self.stack.currentIndex() not in (2, 3))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "inspector"):
            self.side_visibility()

    @property
    def dirty(self):
        return bool(self.loaded and self.skill and self.skill.editable and self.editor.document().isModified())

    def update_controls(self):
        if not self.skill:
            return
        editable = self.skill.editable
        self.back.setEnabled(bool(self.history))
        self.forward.setEnabled(bool(self.future))
        self.crumb.setText(self.skill.name + ("   •" if self.dirty else ""))
        self.crumb.setToolTip(str(self.skill.root))
        self.badge.setText("未保存" if self.dirty else SOURCES[self.skill.source] + ("" if editable else " · 只读"))
        self.badge.setToolTip(self.skill.upstream_note or str(self.skill.root))
        self.merge_btn.setVisible(bool(self.skill.upstream_changes))
        self.merge_btn.setToolTip("\n".join(f"{op}  {name}" for name, op in self.skill.upstream_changes.items()))
        self.add_btn.setVisible(editable)
        self.section_btn.setVisible(outline_actions.available(self))
        self.save_btn.setVisible(editable)
        self.save_btn.setEnabled(self.dirty)
        self.copy_btn.setVisible(not editable)
        self.publish_btn.setVisible(editable)
        self.filename.setText(self.rel)
        self.filename.setToolTip(str(self.skill.root / self.rel))
        for i in (0, 1, 3):
            self.buttons.button(i).setEnabled(bool(self.loaded))
        self.find_btn.setEnabled(bool(self.loaded))
        self.setWindowTitle(("* " if self.dirty else "") + f"{self.rel}  ·  {self.skill.name}  —  SkillTree")
        if self.loaded:
            newline = {"\r\n": "CRLF", "\r": "CR", "\n": "LF"}[self.loaded.newline]
            self.encoding.setText(f"{self.loaded.encoding.upper()}     {newline}")
        else:
            self.encoding.clear()

    def cursor_moved(self):
        if not self.loaded:
            self.position.clear()
            return
        cursor = self.editor.textCursor()
        self.position.setText(f"第 {cursor.blockNumber()+1} 行，第 {cursor.positionInBlock()+1} 列")

    def changed(self):
        if self.loading or not self.skill or not self.loaded:
            return
        self.parse_timer.start()
        self.update_controls()

    def flush(self):
        if self.parse_timer.isActive():
            self.parse_timer.stop()
            self.reparse()

    def reparse(self):
        if not self.skill or not self.loaded:
            return
        self.skill.files[self.rel] = parse(self.rel, self.editor.toPlainText())
        self.nav.update_file(self.skill, self.rel)
        self.inspector.refresh(self.skill, self.rel)
        self.update_controls()

    def save(self):
        if self.busy or not self.dirty:
            return not self.dirty
        try:
            path = under(self.skill.root, self.rel)
            if not self.layout_info.writable(path):
                raise Problem("当前路径不属于可写的工作区。")
            self.flush()
            text = self.editor.toPlainText()
            raw = self.loaded.encode(text)
            atomic_write(path, raw, self.loaded.raw)
            self.loaded.raw, self.loaded.text = raw, text
            self.editor.document().setModified(False)
            self.update_controls()
            self.notify("已保存 · " + self.rel)
            return True
        except (OSError, Problem, UnicodeError, RuntimeError) as exc:
            self.warning(exc)
            return False

    def confirm(self):
        if not self.dirty:
            return True
        b = QMessageBox.StandardButton
        answer = QMessageBox.question(self, "未保存的修改", f"保存对 {self.rel} 的修改吗？",
                                      b.Save | b.Discard | b.Cancel, b.Save)
        if answer == b.Save:
            return self.save()
        if answer == b.Discard:
            self.parse_timer.stop()
            self.editor.load(self.rel, self.loaded.text, False)
            self.flush()
            return True
        return False

    def search(self):
        self.nav.search.setFocus()
        self.nav.search.selectAll()

    def show_find(self):
        if not self.loaded or self.busy:
            return
        self.switch_view(0)
        self.find_bar.show()
        if self.editor.textCursor().hasSelection():
            self.query.setText(self.editor.textCursor().selectedText()[:200])
        self.query.setFocus()
        self.query.selectAll()

    def close_find(self):
        if self.find_bar.isVisible():
            self.find_bar.hide()
            self.editor.setFocus()

    def find_next(self, backward=False):
        text = self.query.text()
        flags = QTextDocument.FindFlag.FindBackward if backward else QTextDocument.FindFlag(0)
        if not text:
            return
        self.found.clear()
        if not self.editor.find(text, flags):
            cursor = self.editor.textCursor()
            self.editor.moveCursor(cursor.MoveOperation.End if backward else cursor.MoveOperation.Start)
            if not self.editor.find(text, flags):
                self.editor.setTextCursor(cursor)
                self.found.setText("无匹配")

    def goto(self):
        if self.loaded:
            line, ok = QInputDialog.getInt(self, "跳到行", "行号", self.here()[2], 1, self.editor.blockCount())
            if ok:
                self.switch_view(0)
                self.editor.jump(line)
                self.locate()

    def create_skill(self):
        if self.busy or not self.confirm():
            return
        dialog = NewSkill(self)
        while dialog.exec():
            try:
                folder = new_skill(self.layout_info, dialog.name.text().strip(), dialog.description.text())
                self.rescan((folder, "SKILL.md", 7), f"已创建技能 · {folder.name}")
                return
            except (OSError, Problem) as exc:
                self.warning(exc)

    def create_file(self):
        if self.busy or not self.skill or not self.skill.editable or not self.confirm():
            return
        name, ok = QInputDialog.getText(self, "新建文件", "输入技能内的相对路径，例如 references/setup.md")
        if ok and name.strip():
            try:
                rel = new_file(self.skill, name.strip())
                self.rescan((self.skill.root, rel, 1), f"已创建文件 · {rel}")
            except (OSError, Problem) as exc:
                self.warning(exc)

    def copy_skill(self):
        actions.copy_skill(self)

    def publish(self):
        actions.publish(self)

    def menu(self):
        actions.show_menu(self)

    def closeEvent(self, event):
        if not self.confirm():
            event.ignore()
            return
        if self.scanner and self.scanner.isRunning():
            self.scanner.requestInterruption()
            self.scanner.wait()
        event.accept()

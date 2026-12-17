"""Expandable file / symbol navigator and bidirectional reference pane."""

from collections import Counter
from pathlib import PurePosixPath

from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QSize, QSignalBlocker
from PyQt6.QtGui import QColor, QBrush
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QVBoxLayout, QTreeWidget, QTreeWidgetItem,
                             QLineEdit, QWidget, QListWidget, QListWidgetItem, QAbstractItemView,
                             QHeaderView, QSplitter)

from .library import SOURCES
from .style import icon, label, tool, symbol_icon, file_icon, BLUE, MUTED

ROLE = Qt.ItemDataRole.UserRole


def row(*widgets, margin=0, gap=6):
    box = QHBoxLayout()
    box.setContentsMargins(margin, 0, margin, 0)
    box.setSpacing(gap)
    for w in widgets:
        if w is None:
            box.addStretch()
        else:
            box.addWidget(w)
    return box


def col(parent, margin=0, gap=0):
    box = QVBoxLayout(parent)
    box.setContentsMargins(margin, margin, margin, margin)
    box.setSpacing(gap)
    return box


def rule():
    line = QFrame()
    line.setObjectName("rule")
    line.setFixedHeight(1)
    return line


class Node(QTreeWidgetItem):
    def __init__(self, parent, title, glyph, *, skill=None, rel="", sym=None, group="", key=None):
        super().__init__(parent, [title])
        self.setIcon(0, glyph)
        self.skill = skill
        self.rel = rel
        self.sym = sym
        self.group = group
        self.key = key or (skill.root if skill else "", rel, (sym.kind, sym.line, sym.title) if sym else "")
        self.haystack = " ".join((title, rel, skill.name if skill else "", group)).casefold()
        if skill:
            self.setToolTip(0, f"{skill.root / rel}" + (f"  ·  L{sym.line}" if sym else ""))
        if sym:
            self.setForeground(0, QBrush(QColor("#526581")))
            self.setText(1, str(sym.line))
        if group:
            self.setForeground(0, QBrush(QColor("#556a88")))
            self.setSizeHint(0, QSize(0, 27))
        self.setTextAlignment(1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.setForeground(1, QBrush(QColor("#8493ac")))
        font = self.font(1)
        font.setPixelSize(11)
        self.setFont(1, font)


class Navigator(QFrame):
    go = pyqtSignal(object, str, int)
    follow = pyqtSignal(object, str, object)

    def __init__(self):
        super().__init__()
        self.setObjectName("sidebar")
        self.setMinimumWidth(240)
        box = col(self, 10, 8)
        collapse = tool("collapse", "折叠所有技能")
        self.total = label("0", "pill")
        box.addLayout(row(label("技能库", "title"), self.total, None, collapse, margin=5))
        self.search = QLineEdit()
        self.search.setPlaceholderText("搜索技能、文件或符号     Ctrl+P")
        self.search.setClearButtonEnabled(True)
        self.search.addAction(icon("search"), QLineEdit.ActionPosition.LeadingPosition)
        box.addWidget(self.search)
        self.tree = tree = QTreeWidget()
        tree.setColumnCount(2)
        tree.setHeaderHidden(True)
        tree.header().setStretchLastSection(False)
        tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        tree.header().setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        tree.setColumnWidth(1, 38)
        tree.setIndentation(15)
        tree.setIconSize(QSize(17, 17))
        tree.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        tree.setAnimated(False)
        tree.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        tree.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        box.addWidget(tree, 1)
        self.empty = label("未匹配到技能、文件或符号", "sub")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.hide()
        box.addWidget(self.empty)
        self.files = {}
        self.groups = {}
        self.before_filter = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(145)
        self.timer.timeout.connect(self.filter)
        self.search.textChanged.connect(lambda _: self.timer.start())
        self.search.returnPressed.connect(self.select_first)
        tree.currentItemChanged.connect(self.activate)
        tree.itemDoubleClicked.connect(self.double)
        tree.setExpandsOnDoubleClick(False)
        tree.itemClicked.connect(self.click)
        collapse.clicked.connect(self.collapse_all)

    def collapse_all(self):
        self.tree.collapseAll()
        for node in self.groups.values():
            node.setExpanded(True)

    def click(self, node, column):
        if not node.rel and not node.skill and node.childCount():
            node.setExpanded(not node.isExpanded())
        elif node.skill and not node.rel:
            node.setExpanded(True)

    def double(self, node, column):
        if node.sym and node.sym.href:
            self.follow.emit(node.skill, node.rel, node.sym)
        elif node.childCount():
            node.setExpanded(not node.isExpanded())

    def activate(self, node, previous=None):
        if not node or not node.skill:
            return
        if node.sym is None and not node.rel:
            node.setExpanded(True)
            entry = self.files.get((node.skill.root, "SKILL.md"))
            if entry:
                entry.setExpanded(True)
        self.go.emit(node.skill, node.rel or "SKILL.md", node.sym.line if node.sym else 1)

    def descendants(self, parent=None):
        if parent is None:
            parent = self.tree.invisibleRootItem()
        for i in range(parent.childCount()):
            child = parent.child(i)
            yield child
            yield from self.descendants(child)

    def expanded(self):
        return {n.key for n in self.descendants() if n.isExpanded()}

    def load(self, catalog):
        old = self.expanded()
        self.tree.setUpdatesEnabled(False)
        with QSignalBlocker(self.tree):
            self.tree.clear()
            self.files = {}
            self.groups = {}
            self.total.setText(str(len(catalog.skills)))
            counts = Counter(s.source for s in catalog.skills)
            for source, title in SOURCES.items():
                if not counts[source] and source != "local":
                    continue
                group = Node(self.tree, title, icon("folder", MUTED), group=source, key=source)
                group.setText(1, str(counts[source]))
                self.groups[source] = group
            for skill in catalog.skills:
                parent = self.groups[skill.source]
                pkg = Node(parent, skill.name, icon("skill", BLUE if skill.editable else "#647eaa"), skill=skill)
                pkg.haystack += " " + skill.description.casefold()
                pkg.setToolTip(0, f"{skill.name}\n{skill.root}\n{skill.description[:400]}")
                pkg.setText(1, str(len(skill.files)))
                if skill.upstream_note:
                    pkg.setToolTip(0, pkg.toolTip(0) + "\n" + skill.upstream_note)
                if skill.upstream_changes:
                    pkg.setText(1, "更新")
                    pkg.setForeground(1, QBrush(QColor("#b55a16")))
                font = pkg.font(0)
                font.setBold(True)
                pkg.setFont(0, font)
                folders = {"": pkg}
                for rel in sorted(skill.files, key=lambda p: (p != "SKILL.md", "/" not in p, p.casefold())):
                    parts = rel.split("/")
                    parent = pkg
                    for i, part in enumerate(parts[:-1]):
                        folder = "/".join(parts[:i + 1])
                        if folder not in folders:
                            folders[folder] = Node(parent, part, icon("folder", "#c28a38"),
                                                   key=(skill.root, folder, "folder"))
                        parent = folders[folder]
                    item = Node(parent, parts[-1], file_icon(rel), skill=skill, rel=rel)
                    self.files[skill.root, rel] = item
                    self.add_symbols(item, skill.files[rel].symbols)
            for n in self.descendants():
                if n.key in old or (n.group and n.group != "plugin" and not old):
                    n.setExpanded(True)
            self.before_filter = None
            self.filter()
        self.tree.setUpdatesEnabled(True)

    def add_symbols(self, parent, symbols):
        skill, rel = parent.skill, parent.rel
        for sym in symbols:
            missing = sym.href and not skill.resolve(rel, sym.href)
            if missing and sym.kind == "mention":
                continue
            title = sym.title.rsplit("/", 1)[-1] if sym.href else sym.title
            node = Node(parent, title, symbol_icon(sym.kind, missing), skill=skill, rel=rel, sym=sym)
            node.haystack += " " + sym.title.casefold()
            if sym.href:
                node.setToolTip(0, f"{sym.href}   ·   L{sym.line}" + ("   ·   引用缺失" if missing else "   ·   双击打开目标"))
            self.add_symbols(node, sym.children)

    def update_file(self, skill, rel):
        node = self.files.get((skill.root, rel))
        if node is None:
            return
        expanded = {(x.sym.kind, x.sym.title) for x in self.descendants(node) if x.isExpanded()}
        with QSignalBlocker(self.tree):
            if self.tree.currentItem() and self.tree.currentItem().sym:
                self.tree.setCurrentItem(node)
            node.takeChildren()
            self.add_symbols(node, skill.files[rel].symbols)
            for x in self.descendants(node):
                x.setExpanded((x.sym.kind, x.sym.title) in expanded)
            if rel == "SKILL.md":
                node.parent().setText(0, skill.name)
                node.parent().haystack = (skill.name + " " + skill.description).casefold()
            if self.search.text():
                self.filter()

    def reveal(self, skill, rel, line=1, expand=False):
        node = self.files.get((skill.root, rel))
        if not node:
            return
        with QSignalBlocker(self.tree):
            if node.isHidden():
                self.search.clear()
                self.filter()
            parent = node.parent()
            while parent:
                parent.setExpanded(True)
                parent = parent.parent()
            if expand:
                node.setExpanded(True)
                for x in self.descendants(node):
                    if x.sym.kind in ("h1", "h2", "h3", "class"):
                        x.setExpanded(True)
            target = next((x for x in self.descendants(node) if x.sym.line == line), node) if line != 1 else node
            self.tree.setCurrentItem(target)
            self.tree.scrollToItem(target, QAbstractItemView.ScrollHint.EnsureVisible)

    def filter(self):
        query = self.search.text().casefold().strip()
        restoring = not query and self.before_filter is not None
        if query and self.before_filter is None:
            self.before_filter = self.expanded()
        def visit(node, inherited=False):
            matches = inherited or bool(query and query in node.haystack)
            descendant = False
            for i in range(node.childCount()):
                descendant = visit(node.child(i), matches) or descendant
            show = not query or matches or descendant
            node.setHidden(not show)
            if query:
                node.setExpanded(descendant and not matches)
            elif self.before_filter is not None:
                node.setExpanded(node.key in self.before_filter)
            return show
        for n in self.groups.values():
            visit(n)
        if not query:
            self.before_filter = None
        if restoring:
            current = self.tree.currentItem()
            if current and current.skill:
                parent = current.parent()
                while parent:
                    parent.setExpanded(True)
                    parent = parent.parent()
                self.tree.scrollToItem(current)
        self.empty.setVisible(bool(query) and not any(not n.isHidden() for n in self.groups.values()))

    def select_first(self):
        self.timer.stop()
        self.filter()
        q = self.search.text().strip().casefold()
        for n in self.descendants():
            if not n.isHidden() and n.skill and q in n.haystack:
                self.tree.setCurrentItem(n)
                self.tree.setFocus()
                break


class Inspector(QFrame):
    go = pyqtSignal(str, int)

    def __init__(self):
        super().__init__()
        self.setObjectName("base")
        self.setMinimumWidth(195)
        box = col(self)
        box.addSpacing(14)
        self.count = label("", "pill")
        box.addLayout(row(label("文件引用", "title"), self.count, None, margin=16))
        box.addSpacing(12)
        self.lists = []
        splitter = QSplitter(Qt.Orientation.Vertical)
        for name in ("引用了", "被引用", "技能检查"):
            panel = QWidget()
            area = col(panel, 8, 4)
            area.addLayout(row(label(name, "sub"), None, margin=7))
            items = QListWidget()
            items.setTextElideMode(Qt.TextElideMode.ElideMiddle)
            items.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            items.itemClicked.connect(self.clicked)
            items.itemActivated.connect(self.clicked)
            area.addWidget(items)
            splitter.addWidget(panel)
            self.lists.append(items)
        splitter.setHandleWidth(1)
        splitter.setSizes([210, 180, 175])
        box.addWidget(splitter, 1)

    def clicked(self, item):
        if dest := item.data(ROLE):
            self.go.emit(*dest)

    @staticmethod
    def add(items, glyph, text, dest=None, tip=""):
        item = QListWidgetItem(glyph, text)
        if dest:
            item.setData(ROLE, dest)
        else:
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            item.setForeground(QBrush(QColor("#8292a8")))
        item.setToolTip(tip or text)
        items.addItem(item)

    def refresh(self, skill, rel):
        outgoing, incoming, errors = self.lists
        for items in self.lists:
            items.clear()
        seen = set()
        for path, doc in skill.files.items():
            for link in doc.links:
                target = skill.resolve(path, link.href)
                if not target or (path, target) in seen:
                    continue
                seen.add((path, target))
                if path == rel:
                    self.add(outgoing, file_icon(target[0]), PurePosixPath(target[0]).name,
                             target, f"{link.href}   ·   L{link.line}")
                if target[0] == rel and path != rel:
                    self.add(incoming, icon("in", "#0b8a78"), PurePosixPath(path).name,
                             (path, link.line), f"{path}   ·   L{link.line}")
        self.count.setText(str(outgoing.count() + incoming.count()))
        for items, info in ((outgoing, "没有本地引用"), (incoming, "没有文件指向这里")):
            if not items.count():
                self.add(items, icon("minus", "#a7b4c6"), info)
        issues = skill.issues()
        if not issues:
            self.add(errors, icon("check", "#14846e"), "未发现问题")
        for path, line, msg in issues:
            self.add(errors, icon("warn", "#be7621"), msg, (path, line), f"{path}   ·   L{line}\n{msg}")

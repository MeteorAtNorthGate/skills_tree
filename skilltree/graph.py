"""A file graph derived from actual local references; the editor remains the source of truth."""

from collections import defaultdict, deque
from pathlib import PurePosixPath

from PyQt6.QtCore import pyqtSignal, Qt, QRectF, QPointF, QTimer
from PyQt6.QtGui import (QColor, QBrush, QPen, QPainter, QPainterPath, QPolygonF,
                         QFont, QFontMetrics)
from PyQt6.QtWidgets import (QGraphicsObject, QGraphicsView, QGraphicsScene, QWidget,
                             QCheckBox)
from .navigation import row, col
from .style import file_icon, label, tool, BLUE, MUTED

W, H = 198, 62
DX, DY = 274, 107


def graph_data(skill, current, all_files=False):
    entry = "SKILL.md"
    edges = defaultdict(list)
    children = defaultdict(list)
    include = {entry, current}
    for src, doc in skill.files.items():
        for sym in doc.links:
            target = skill.resolve(src, sym.href)
            if not target or target[0] == src:
                continue
            dst = target[0]
            if not edges[src, dst]:
                children[src].append(dst)
            edges[src, dst].append(sym.line)
            include.update([src, dst])
    if all_files:
        include.update(skill.files)
    # Shortest hop count keeps cycles and shared subgraphs finite.
    levels = {entry: 0}
    queue = deque([entry])
    while queue:
        src = queue.popleft()
        for dst in children[src]:
            if dst not in levels:
                levels[dst] = levels[src] + 1
                queue.append(dst)
    cols = defaultdict(list)
    for src, level in levels.items():
        cols[level].append(src)
    for src in sorted(include.difference(levels)):
        cols[0].append(src)
    positions = {}
    for level, paths in cols.items():
        for i, path in enumerate(paths):
            positions[path] = (level * DX, (i - (len(paths) - 1) / 2) * DY)
    return positions, edges


class FileNode(QGraphicsObject):
    def __init__(self, path, active, callback):
        super().__init__()
        self.path, self.active, self.callback = path, active, callback
        self.hovered = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(path)
        self.setAcceptHoverEvents(True)
        self.setZValue(2)

    def boundingRect(self):
        return QRectF(-2, -2, W + 4, H + 4)

    def hoverEnterEvent(self, event):
        self.hovered = True
        self.update()

    def hoverLeaveEvent(self, event):
        self.hovered = False
        self.update()

    def mousePressEvent(self, event):
        event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.boundingRect().contains(event.pos()):
            QTimer.singleShot(0, lambda: self.callback(self.path))

    def paint(self, painter, option, widget=None):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(BLUE if self.active or self.hovered else "#c5d1e2"), 1.6 if self.active else 1))
        painter.setBrush(QBrush(QColor("#eef4ff" if self.active else "#ffffff")))
        painter.drawRoundedRect(QRectF(0, 0, W, H), 9, 9)
        file_icon(self.path).paint(painter, 12, 20, 22, 22)
        font = QFont("Microsoft YaHei UI")
        font.setPixelSize(13)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor("#214cb3" if self.active else "#23324c"))
        path = PurePosixPath(self.path)
        painter.drawText(43, 25, QFontMetrics(font).elidedText(path.name, Qt.TextElideMode.ElideMiddle, W - 53))
        font.setPixelSize(11)
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(QColor(MUTED))
        sub = "技能入口" if self.path == "SKILL.md" else str(path.parent) + "/"
        painter.drawText(43, 45, QFontMetrics(font).elidedText(sub, Qt.TextElideMode.ElideMiddle, W - 50))


class Canvas(QGraphicsView):
    def zoom(self, k):
        if .12 <= self.transform().m11() * k <= 3:
            self.scale(k, k)

    def wheelEvent(self, event):
        self.zoom(1.14 if event.angleDelta().y() > 0 else 1 / 1.14)
        event.accept()

    def drawBackground(self, painter, rect):
        painter.fillRect(rect, QColor("#f8fafd"))
        gap = 20 if self.transform().m11() > .6 else 60
        painter.setPen(QPen(QColor("#dbe3f1"), 1.3))
        for x in range(int(rect.left() // gap) * gap, int(rect.right()) + 1, gap):
            for y in range(int(rect.top() // gap) * gap, int(rect.bottom()) + 1, gap):
                painter.drawPoint(x, y)


class Graph(QWidget):
    navigate = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.skill = None
        box = col(self)
        self.caption = label("", "sub")
        self.show_all = QCheckBox("显示无引用文件")
        self.show_all.toggled.connect(self.redraw)
        self.scene = QGraphicsScene(self)
        self.view = Canvas(self.scene)
        self.view.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.view.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.view.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        box.addWidget(self.view, 1)
        minus, plus, fit = tool("minus", "缩小"), tool("add", "放大"), tool("fit", "适应窗口")
        minus.clicked.connect(lambda: self.view.zoom(1 / 1.2))
        plus.clicked.connect(lambda: self.view.zoom(1.2))
        fit.clicked.connect(self.fit)
        box.addLayout(row(self.caption, None, self.show_all, minus, plus, fit, margin=12))
        box.addSpacing(4)

    def fit(self):
        self.view.resetTransform()
        r = self.scene.itemsBoundingRect().adjusted(-26, -26, 26, 26)
        if r.isEmpty():
            return
        self.view.fitInView(r, Qt.AspectRatioMode.KeepAspectRatio)
        factor = self.view.transform().m11()
        if factor > 1.12 or factor < .48:
            self.view.resetTransform()
            self.view.scale(1.12 if factor > 1 else .48, 1.12 if factor > 1 else .48)
            self.view.centerOn(self.current_node)

    def render_skill(self, skill, rel):
        self.skill, self.current = skill, rel
        self.redraw()

    def redraw(self):
        if not self.skill:
            return
        positions, edges = graph_data(self.skill, self.current, self.show_all.isChecked())
        self.scene.clear()
        self.caption.setText(f"{len(positions)} 个文件  ·  {len(edges)} 条引用")
        for path, pos in positions.items():
            node = FileNode(path, path == self.current, self.navigate.emit)
            self.scene.addItem(node)
            node.setPos(*pos)
            if node.active:
                self.current_node = node
        for (src, dst), lines in edges.items():
            x1, y1 = positions[src]
            x2, y2 = positions[dst]
            p = QPainterPath()
            if x2 == x1:
                p.moveTo(x1, y1 + H / 2)
                p.cubicTo(x1 - 46, y1 + H / 2, x2 - 46, y2 + H / 2, x2, y2 + H / 2)
                end, direction = QPointF(x2, y2 + H / 2), 1
            elif x2 - x1 == DX:
                p.moveTo(x1 + W, y1 + H / 2)
                p.cubicTo(x1 + W + 43, y1 + H / 2, x2 - 43, y2 + H / 2, x2, y2 + H / 2)
                end, direction = QPointF(x2, y2 + H / 2), 1
            else:
                p.moveTo(x1 + W / 2, y1)
                top = min(y for _, y in positions.values()) - 36
                end, direction = QPointF(x2 + W, y2 + H / 3), -1
                p.cubicTo(x1 + W / 2, top, x2 + W + 65, top, x2 + W + 42, y2 + H / 3)
                p.lineTo(end)
            color = QColor(BLUE if src == self.current else "#669da0" if dst == self.current else "#96a7c1")
            edge = self.scene.addPath(p, QPen(color, 1.6))
            edge.setToolTip(f"{src} → {dst}\n" + ", ".join(f"L{x}" for x in lines))
            self.scene.addPolygon(QPolygonF([end, end + QPointF(-8 * direction, 4),
                                             end + QPointF(-8 * direction, -4)]), QPen(color), QBrush(color))
        self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-180, -180, 180, 180))
        QTimer.singleShot(0, self.fit)

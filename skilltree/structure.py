"""A collapsible outline canvas for a single file, including its outgoing references."""

from PyQt6.QtCore import QRectF, Qt, pyqtSignal, QTimer
from PyQt6.QtGui import QPainter, QFont, QFontMetrics, QPainterPath, QPen, QColor, QBrush
from PyQt6.QtWidgets import QGraphicsObject, QGraphicsScene, QWidget

from .graph import Canvas
from .navigation import col, row
from .outline import Symbol, walk
from .style import BLUE, MUTED, button, file_icon, label, symbol_icon, tool

WIDTH, HEIGHT = 180, 46
COLUMN = WIDTH + 38
SPACE = HEIGHT + 16


class OutlineBox(QGraphicsObject):
    def __init__(self, sym, children, folded, callback):
        super().__init__()
        self.sym = sym
        self.children = children
        self.folded = folded
        self.callback = callback
        self.hovered = False
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f"{sym.title}   ·   L{sym.line}" if sym.line else sym.title)
        self.setZValue(1)

    def boundingRect(self):
        return QRectF(-2, -2, WIDTH + 14, HEIGHT + 4)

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
            fold = self.children and event.pos().x() >= WIDTH - 15
            QTimer.singleShot(0, lambda: self.callback(self.sym, fold))

    def paint(self, painter, option, widget=None):
        node = self.sym
        root = node.kind == "file"
        color = BLUE if root or self.hovered else "#9acbc3" if node.href else "#c9d5e6"
        bg = "#eef4ff" if root else "#f1fbf8" if node.href else "white"
        painter.setPen(QPen(QColor(color), 1.6 if root else 1))
        painter.setBrush(QBrush(QColor(bg)))
        painter.drawRoundedRect(QRectF(0, 0, WIDTH, HEIGHT), 8, 8)
        glyph = file_icon(node.title) if root else symbol_icon(node.kind)
        glyph.paint(painter, 11, 13, 19, 19)
        title = node.title.split("/")[-1] if node.href or root else node.title
        font = QFont("Microsoft YaHei UI")
        font.setPixelSize(13)
        font.setBold(root or node.kind in ("h1", "class"))
        painter.setFont(font)
        painter.setPen(QColor("#244caa" if root else "#192d48"))
        painter.drawText(37, 20, QFontMetrics(font).elidedText(title, Qt.TextElideMode.ElideMiddle, WIDTH - 52))
        font.setPixelSize(11)
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(QColor(MUTED))
        detail = "当前文件" if root else f"L{node.line}"
        if self.children:
            detail += f"   ·   {len(self.children)} 个分支"
        elif node.href:
            detail += "   ·   本地引用"
        painter.drawText(37, 36, detail)
        if self.children:
            painter.setPen(QPen(QColor("#b1c5e7"), 1))
            painter.setBrush(QColor("#ffffff"))
            painter.drawEllipse(QRectF(WIDTH - 9, HEIGHT / 2 - 9, 18, 18))
            painter.setPen(QPen(QColor(BLUE), 1.5))
            painter.drawLine(WIDTH - 4, HEIGHT//2, WIDTH + 4, HEIGHT//2)
            if self.folded:
                painter.drawLine(WIDTH, HEIGHT//2 - 4, WIDTH, HEIGHT//2 + 4)


class Structure(QWidget):
    navigate = pyqtSignal(int)
    link = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.root = None
        self.scene = QGraphicsScene(self)
        self.view = Canvas(self.scene)
        self.view.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.view.setDragMode(Canvas.DragMode.ScrollHandDrag)
        self.view.setTransformationAnchor(Canvas.ViewportAnchor.AnchorUnderMouse)
        box = col(self)
        box.addWidget(self.view, 1)
        self.caption = label("", "sub")
        expand = button("全部展开")
        collapse = button("收起分支")
        expand.clicked.connect(lambda: self.depth(None))
        collapse.clicked.connect(lambda: self.depth(1))
        minus, plus, fit = tool("minus", "缩小"), tool("add", "放大"), tool("fit", "适应窗口")
        minus.clicked.connect(lambda: self.view.zoom(1/1.16))
        plus.clicked.connect(lambda: self.view.zoom(1.16))
        fit.clicked.connect(self.fit)
        box.addLayout(row(self.caption, None, expand, collapse, minus, plus, fit, margin=12))
        box.addSpacing(4)

    def render_outline(self, skill, rel):
        self.skill, self.rel = skill, rel
        self.root = Symbol(rel, 1, "file", skill.files[rel].symbols)
        count = sum(1 for _ in walk(self.root.children))
        self.folded = {id(n) for n in walk(self.root.children) if n.kind == "yaml"}
        if count > 70:
            self.depth(2)
        else:
            self.redraw()

    def depth(self, limit):
        self.folded = set()
        if limit:
            def visit(node, level):
                if level >= limit and node.children:
                    self.folded.add(id(node))
                for child in node.children:
                    visit(child, level + 1)
            visit(self.root, 0)
        self.redraw()

    def clicked(self, node, fold):
        if fold:
            self.folded.symmetric_difference_update({id(node)})
            self.redraw()
        elif node.href and self.skill.resolve(self.rel, node.href):
            self.link.emit(node.href)
        else:
            self.navigate.emit(node.line)

    def redraw(self):
        self.scene.clear()
        self.boxes = []
        line_pen = QPen(QColor("#a6b9d8"), 1.45)
        y = 0

        def add(sym, depth):
            nonlocal y
            x = depth * COLUMN
            children = [n for n in sym.children
                        if n.kind != "mention" or self.skill.resolve(self.rel, n.href)]
            folded = id(sym) in self.folded
            child_y = [] if folded else [add(node, depth + 1) for node in children]
            if child_y:
                center = (child_y[0] + child_y[-1]) / 2
            else:
                center = y
                y += SPACE
            node = OutlineBox(sym, children, folded, self.clicked)
            self.boxes.append(node)
            self.scene.addItem(node)
            node.setPos(x, center - HEIGHT / 2)
            for end in child_y:
                curve = QPainterPath()
                curve.moveTo(x + WIDTH + 8, center)
                curve.cubicTo(x + WIDTH + 27, center, x + WIDTH + 16, end, x + COLUMN, end)
                self.scene.addPath(curve, line_pen)
            return center

        add(self.root, 0)
        self.caption.setText(f"{len(self.boxes)} 个节点   ·   点选定位，滚轮缩放")
        self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-45, -45, 45, 45))
        QTimer.singleShot(0, self.fit)

    def fit(self):
        if not self.root:
            return
        self.view.resetTransform()
        self.view.fitInView(self.scene.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
        scale = self.view.transform().m11()
        if scale > 1.12 or scale < .72:
            self.view.resetTransform()
            self.view.scale(*([1.12 if scale > 1 else .72] * 2))
            self.view.centerOn(self.boxes[-1])

"""A day of temperature readings, sampled every five minutes."""

import sys
from datetime import date, timedelta
from math import ceil, floor

from PyQt6.QtCore import QDate, QPoint, QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import (
    QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF,
)
from PyQt6.QtWidgets import (
    QAbstractButton, QApplication, QButtonGroup, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QMainWindow, QPushButton, QSizePolicy, QVBoxLayout,
    QWidget,
)

import fixture


INK = "#17253C"
MUTED = "#57677E"
EDGE = "#D7DFEA"
ACCENT = "#2464DF"
SOFT = "#EAF2FF"
PAPER = "#F4F7FB"
COLORS = ("#2468EB", "#EF7623", "#0B9985", "#9353D9", "#D1396A", "#70851F")
WEEK = "一二三四五六日"
ALIGN = Qt.AlignmentFlag
CENTER = ALIGN.AlignCenter
KEY = Qt.Key
ROUND = Qt.PenCapStyle.RoundCap
NO_PEN = Qt.PenStyle.NoPen
NO_FILL = Qt.BrushStyle.NoBrush
PAD = 28
GRID_GAP = 12


def font(size, bold=False, numbers=False):
    f = QFont("Segoe UI" if numbers else "Microsoft YaHei UI")
    f.setPixelSize(size)
    if bold:
        f.setWeight(QFont.Weight.DemiBold if numbers else QFont.Weight.Bold)
    return f


def pen(color, width):
    return QPen(QColor(color), width, Qt.PenStyle.SolidLine, ROUND, Qt.PenJoinStyle.RoundJoin)


def tint(color, opacity):
    c = QColor(color)
    c.setAlpha(opacity)
    return c


def label(text, size, bold=False, color=INK):
    w = QLabel(text)
    w.setFont(font(size, bold))
    w.setStyleSheet(f"color: {color}")
    return w


def rule(vertical=False):
    w = QFrame()
    if vertical:
        w.setFixedSize(1, 16)
    else:
        w.setFixedHeight(1)
    w.setStyleSheet("background: #DFE5EE")
    return w


def glyph(name, size, color=MUTED):
    """Draw the small toolbar symbols on a 24-unit grid."""
    pix = QPixmap(size * 3, size * 3)
    pix.fill(Qt.GlobalColor.transparent)
    pix.setDevicePixelRatio(3)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 24, size / 24)
    p.setPen(pen(color, 1.9))
    if name == "logo":
        p.setPen(NO_PEN)
        p.setBrush(QColor(ACCENT))
        p.drawRoundedRect(QRectF(0, 0, 24, 24), 6, 6)
        p.setPen(pen("white", 1.6))
        p.setBrush(NO_FILL)
        tube = QPainterPath(QPointF(7.5, 13.1))
        tube.lineTo(7.5, 6.7)
        tube.cubicTo(7.5, 3.4, 12.5, 3.4, 12.5, 6.7)
        tube.lineTo(12.5, 13.1)
        tube.arcTo(QRectF(6.1, 12.2, 7.8, 7.8), 50, -280)
        p.drawPath(tube)
        p.drawLine(QPointF(10, 10), QPointF(10, 16))
        p.setBrush(QColor("white"))
        p.drawEllipse(QPointF(10, 16.1), .7, .7)
        for i in range(3):
            p.drawLine(QPointF(15.4, 6 + i * 3), QPointF(18.4 - i % 2, 6 + i * 3))
    elif name == "calendar":
        p.drawRoundedRect(QRectF(3, 5, 18, 16), 2.5, 2.5)
        p.drawLine(7, 3, 7, 7)
        p.drawLine(17, 3, 17, 7)
        p.drawLine(3, 10, 21, 10)
        p.drawLine(8, 15, 11, 15)
    elif name == "clock":
        p.drawEllipse(QPointF(12, 12), 9.5, 9.5)
        p.drawPolyline(QPolygonF([QPointF(12, 6.5), QPointF(12, 12), QPointF(16, 14)]))
    else:
        p.translate(12, 12)
        p.rotate({"prev": 180, "next": 0, "down": 90}[name])
        p.drawPolyline(QPolygonF([QPointF(-2.5, -5), QPointF(2.5, 0), QPointF(-2.5, 5)]))
    p.end()
    return pix


BUTTON_STYLE = f"""
QPushButton {{
    background: white;
    border: 1px solid {EDGE};
    border-radius: 6px;
    color: {INK};
    padding: 0 10px;
}}
QPushButton[flat="true"] {{ background:transparent; border: 1px solid transparent; color: {ACCENT}; padding: 0 4px; }}
QPushButton:hover {{ background: {SOFT}; color: {ACCENT}; }}
QPushButton:pressed {{ background: #D6E6FF; }}
QPushButton:focus {{ border: 1px solid {ACCENT}; }}
QPushButton:disabled {{ color: #94A1B4; }}
"""


def button(text="", icon="", flat=False, height=38):
    b = QPushButton(text)
    b.setFlat(flat)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setFont(font(14))
    b.setFixedHeight(height)
    b.setStyleSheet(BUTTON_STYLE)
    if icon:
        b.setIcon(QIcon(glyph(icon, 20)))
        b.setIconSize(QSize(20, 20))
        if not text:
            b.setFixedWidth(height)
    return b


class Calendar(QWidget):
    """A keyboard-navigable day, month and year picker."""

    chosen = pyqtSignal(object)

    def __init__(self, parent):
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(350, 374)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setStyleSheet(BUTTON_STYLE)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(6)
        bar = QHBoxLayout()
        self.prev = button(icon="prev", flat=True, height=34)
        self.next = button(icon="next", flat=True, height=34)
        self.prev.clicked.connect(lambda: self.flip(-1))
        self.next.clicked.connect(lambda: self.flip(1))
        self.title = button(flat=True, height=34)
        self.title.setFont(font(16, True))
        self.title.setIcon(QIcon(glyph("down", 16)))
        self.title.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.title.setStyleSheet(BUTTON_STYLE + f"QPushButton[flat=true] {{color: {INK};}}")
        self.title.clicked.connect(self.go_up)
        bar.addWidget(self.prev)
        bar.addStretch()
        bar.addWidget(self.title)
        bar.addStretch()
        bar.addWidget(self.next)
        layout.addLayout(bar)
        self.grid = QGridLayout()
        self.grid.setSpacing(0)
        layout.addLayout(self.grid, 1)
        self.weekdays = [label(s, 13, color=MUTED) for s in WEEK]
        for w in self.weekdays:
            w.setAlignment(CENTER)
            w.setFixedHeight(30)
        self.cells = []
        for i in range(42):
            b = QPushButton()
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda checked, j=i: self.activate(j))
            self.cells.append(b)
        layout.addWidget(rule())
        footer = QHBoxLayout()
        today = button("今天", flat=True, height=30)
        today.clicked.connect(lambda: self.choose(QDate.currentDate()))
        cancel = button("取消", flat=True, height=30)
        cancel.clicked.connect(self.close)
        footer.addWidget(today)
        footer.addStretch()
        footer.addWidget(cancel)
        layout.addLayout(footer)

    def open_at(self, anchor, selected):
        self.selected = self.cursor_date = QDate(selected)
        self.level = 0
        self.refresh()
        pos = anchor.mapToGlobal(QPoint(anchor.width() // 2 - self.width() // 2,
                                        anchor.height() - 6))
        screen = anchor.screen().availableGeometry()
        # Preserve the anchor when the main window spans multiple screens.
        if screen.contains(anchor.mapToGlobal(anchor.rect().center())):
            pos.setX(max(screen.left(), min(pos.x(), screen.right() - self.width())))
        if pos.y() + self.height() > screen.bottom() and anchor.window().height() <= screen.height():
            pos.setY(max(screen.top(), anchor.mapToGlobal(QPoint(0, 6)).y() - self.height()))
        self.move(pos)
        self.show()
        self.setFocus()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(14, 12, -14, -16)
        p.setPen(NO_PEN)
        for i in range(13, 0, -1):
            p.setBrush(tint("#172B4A", 2 + (13-i)//2))
            p.drawRoundedRect(r.adjusted(-i, 2-i, i, 2+i), 10+i, 10+i)
        p.setBrush(QColor("white"))
        p.setPen(pen(EDGE, 1))
        p.drawRoundedRect(r, 10, 10)

    def go_up(self):
        self.level = (self.level + 1) % 3
        self.refresh()
        self.setFocus()

    def offset(self, step):
        if self.level == 0:
            return self.cursor_date.addMonths(step)
        return self.cursor_date.addYears(step if self.level == 1 else 12 * step)

    @staticmethod
    def valid(d):
        return d.isValid() and 1 <= d.year() <= 9999

    def flip(self, step):
        d = self.offset(step)
        if self.valid(d):
            self.cursor_date = d
            self.refresh()
            self.setFocus()

    def refresh(self):
        while self.grid.count():
            self.grid.takeAt(0).widget().hide()
        d = self.cursor_date
        first = QDate(d.year(), d.month(), 1)
        year0 = (d.year()-1) // 12 * 12 + 1
        titles = (f"{d.year()}年 {d.month()}月", f"{d.year()}年", f"{year0} – {year0+11}年")
        self.title.setText(titles[self.level])
        self.title.setToolTip(("选择月份", "选择年份", "返回日历")[self.level])
        for sign, b in ((-1, self.prev), (1, self.next)):
            b.setEnabled(self.valid(self.offset(sign)))
            b.setToolTip(("上" if sign < 0 else "下") + ("个月", "一年", "一组年份")[self.level])
        if not self.level:
            for i, w in enumerate(self.weekdays):
                self.grid.addWidget(w, 0, i)
                w.show()
        self.values = []
        today = QDate.currentDate()
        for i, b in enumerate(self.cells[:12 if self.level else 42]):
            if self.level == 0:
                value = first.addDays(1-first.dayOfWeek()+i)
                text = str(value.day())
                active, focus = value == self.selected, value == d
                muted, current = value.month() != d.month(), value == today
                row, col = i//7 + 1, i%7
                b.setFixedSize(36, 34)
                b.setAccessibleName(value.toString("yyyy年M月d日"))
            else:
                value = (d.addMonths(i+1-d.month()) if self.level == 1
                         else d.addYears(year0+i-d.year()))
                text = f"{i+1}月" if self.level == 1 else str(year0+i)
                active = focus = value == d
                muted = current = False
                row, col = i//3, i%3
                b.setFixedSize(82, 42)
                b.setAccessibleName(text)
            self.values.append(value)
            b.setText(text)
            b.setEnabled(self.valid(value))
            b.setFont(font(14, active or current, self.level != 1))
            color = "white" if active else ACCENT if current else "#8995A7" if muted else INK
            edge = ACCENT if focus or current else "transparent"
            b.setStyleSheet(f"""
                QPushButton {{ border: 1px solid {edge}; border-radius: 7px;
                    color: {color}; background: {ACCENT if active else 'white'}; }}
                QPushButton:hover {{ background: {'#1E53BD' if active else SOFT}; }}
                QPushButton:disabled {{ color: #BCC7D5; }}
            """)
            self.grid.addWidget(b, row, col, CENTER)
            b.show()

    def activate(self, index):
        self.cursor_date = self.values[index]
        if self.level:
            self.level -= 1
            self.refresh()
            self.setFocus()
        else:
            self.choose(self.cursor_date)

    def choose(self, day):
        self.close()
        self.chosen.emit(day.toPyDate())

    def keyPressEvent(self, event):
        k = event.key()
        if k == KEY.Key_Escape:
            self.close()
        elif k in (KEY.Key_PageUp, KEY.Key_PageDown):
            self.flip(-1 if k == KEY.Key_PageUp else 1)
        elif k in (KEY.Key_Enter, KEY.Key_Return, KEY.Key_Space) and self.hasFocus():
            self.activate(self.values.index(self.cursor_date))
        elif k in (KEY.Key_Left, KEY.Key_Right, KEY.Key_Up, KEY.Key_Down):
            n = 3 if self.level else 7
            step = {KEY.Key_Left:-1, KEY.Key_Right:1, KEY.Key_Up:-n, KEY.Key_Down:n}[k]
            d = self.cursor_date
            new = (d.addDays, d.addMonths, d.addYears)[self.level](step)
            if self.valid(new):
                self.cursor_date = new
                self.refresh()
                self.setFocus()
        else:
            super().keyPressEvent(event)


class Channel(QAbstractButton):
    def __init__(self, index, name):
        super().__init__()
        self.setCheckable(True)
        self.setText(name)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(102)
        self.setChecked(index < 2)
        self.color = COLORS[index]
        self.value = 0

    def set_value(self, value):
        self.value = value
        self.setAccessibleName(f"{self.text()}，最新温度 {value:.1f} 摄氏度")
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        checked = self.isChecked()
        active = self.underMouse() or self.hasFocus()
        c = self.color
        frame = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setBrush(QColor("white"))
        p.setPen(NO_PEN)
        p.drawRoundedRect(frame, 9, 9)
        p.setBrush(tint(c, 28 if self.isDown() else 17 if checked else 8 if active else 0))
        p.setPen(pen(c if checked or active else EDGE, 2 if self.hasFocus() else 1.4 if checked else 1))
        p.drawRoundedRect(frame, 9, 9)
        inset = 16 if self.width() >= 160 else 12
        x = self.width() - inset - 17
        p.setPen(pen(c if checked else "#ACB9CC", 1.4))
        p.setBrush(QColor(c if checked else "white"))
        p.drawRoundedRect(QRectF(x, 18, 16, 16), 4, 4)
        if checked:
            p.setPen(pen("white", 2))
            p.drawPolyline(QPolygonF([QPointF(x+3.6, 26), QPointF(x+6.6, 29.2), QPointF(x+12.6, 23)]))
        p.setFont(font(15 if self.width() >= 144 else 14, checked))
        p.setPen(QColor(INK if checked else MUTED))
        p.drawText(QRectF(inset, 12, x-inset, 28), ALIGN.AlignVCenter, self.text())
        p.setFont(font(30, True, True))
        p.setPen(QColor(c).darker(119 if c == COLORS[1] else 110) if checked else QColor(MUTED))
        value = f"{self.value:.1f}"
        p.drawText(QPointF(inset-1, 79), value)
        x = inset + p.fontMetrics().horizontalAdvance(value) + 5
        p.setFont(font(17, False, True))
        p.drawText(QPointF(x, 78), "°C")


def sample_time(index):
    minutes = round(fixture.HOURS[index] * 60)
    return f"{minutes // 60:02}:{minutes % 60:02}"


def dot(p, x, y, color, radius=4):
    p.setPen(pen(color, 2.3))
    p.setBrush(QColor("white"))
    p.drawEllipse(QPointF(x, y), radius, radius)


class Legend(QWidget):
    active = ()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        names = [fixture.CHANNELS[i] for i in self.active]
        if not names:
            return
        p.setFont(font(14))
        text_width = sum(p.fontMetrics().horizontalAdvance(name) for name in names)
        available = (self.width() - text_width + 12) // len(names)
        if available < 36:
            p.setFont(font(13))
            text_width = sum(p.fontMetrics().horizontalAdvance(name) for name in names)
            available = (self.width() - text_width + 12) // len(names)
        step = min(60, available)
        mark = min(30, step - 18)
        x = 0
        y = self.height()/2
        for i, name in zip(self.active, names):
            p.setPen(pen(COLORS[i], 2.5))
            p.drawLine(QPointF(x+2, y), QPointF(x+mark-2, y))
            dot(p, x+mark/2, y, COLORS[i], 3.5)
            p.setPen(QColor(INK))
            w = p.fontMetrics().horizontalAdvance(name)
            p.drawText(QRectF(x+mark+6, 0, w+2, self.height()), ALIGN.AlignVCenter, name)
            x += w + step


class Plot(QWidget):
    spans = ((0, 24), (0, 12), (12, 24))

    def __init__(self):
        super().__init__()
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("温度曲线，左右方向键查看各时刻温度")
        self.span = 0
        self.active = ()
        self.index = None
        self.area = QRectF()

    def refresh(self, data, active, span):
        self.data, self.active, self.span = data, active, span
        self.start, self.end = self.spans[span]
        self.first = self.start * 12
        self.last = min(self.end * 12, len(fixture.HOURS)-1)
        self.index = None
        self.update()

    def mouseMoveEvent(self, event):
        if self.active and self.area.contains(event.position()):
            frac = (event.position().x()-self.area.left())/self.area.width()
            self.index = min(self.last, self.first + round(frac * (self.end-self.start)*12))
        else:
            self.index = None
        self.update()

    def leaveEvent(self, event):
        self.index = None
        self.update()

    def focusOutEvent(self, event):
        self.index = None
        self.update()

    def keyPressEvent(self, event):
        k = event.key()
        if k == KEY.Key_Escape:
            self.index = None
        elif k in (KEY.Key_Left, KEY.Key_Right) and self.active:
            if self.index is None:
                self.index = self.last if k == KEY.Key_Left else self.first
            else:
                self.index = max(self.first, min(self.last, self.index + (1 if k == KEY.Key_Right else -1)))
        else:
            super().keyPressEvent(event)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.active:
            p.setFont(font(16))
            p.setPen(QColor(MUTED))
            p.drawText(self.rect(), CENTER, "勾选下方通道以查看温度曲线")
            return
        r = self.area = QRectF(self.rect()).adjusted(39, 17, -23, -38)
        series = [self.data[i][self.first:self.last+1] for i in self.active]
        low = min(map(min, series))
        high = max(map(max, series))
        step = 10 if high-low > 36 else 5
        lower = floor((low-.7)/step)*step
        upper = ceil((high+.7)/step)*step

        def x(hour):
            return r.left() + (hour-self.start)/(self.end-self.start)*r.width()

        def y(temp):
            return r.bottom() - (temp-lower)/(upper-lower)*r.height()

        p.setFont(font(14, numbers=True))
        for hour in range(self.start, self.end+1, 1 if self.span else 2):
            xx = round(x(hour)) + .5
            p.setPen(QPen(QColor("#E7ECF3"), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(xx, r.top()), QPointF(xx, r.bottom()))
            p.setPen(QColor(MUTED))
            p.drawText(QRectF(xx-25, r.bottom()+9, 50, 23), CENTER, f"{hour:02}:00")
        for t in range(lower, upper+1, step):
            yy = round(y(t)) + .5
            p.setPen(pen("#CCD6E4" if t == lower else "#E3E9F1", 1))
            p.drawLine(QPointF(r.left(), yy), QPointF(r.right(), yy))
            p.setPen(QColor(MUTED))
            p.drawText(QRectF(0, yy-12, r.left()-14, 24), ALIGN.AlignRight | ALIGN.AlignVCenter, str(t))
        if self.index is not None:
            at = x(fixture.HOURS[self.index])
            p.setPen(QPen(QColor("#8797AC"), 1.2, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(at, r.top()), QPointF(at, r.bottom()))
        for i in self.active:
            points = QPolygonF([QPointF(x(fixture.HOURS[j]), y(self.data[i][j]))
                                for j in range(self.first, self.last+1)])
            p.setBrush(NO_FILL)
            p.setPen(pen(COLORS[i], 2.5))
            p.drawPolyline(points)
            dot(p, points[-1].x(), points[-1].y(), COLORS[i])
        if self.index is not None:
            for i in self.active:
                dot(p, at, y(self.data[i][self.index]), COLORS[i], 4.5)
            self.draw_details(p, at)
        if self.hasFocus() and self.index is None:
            p.setPen(QPen(QColor(ACCENT), 1, Qt.PenStyle.DotLine))
            p.setBrush(NO_FILL)
            p.drawRect(r)

    def draw_details(self, p, at):
        width = 194
        line = min(26, int((self.area.height()-36) / len(self.active)))
        height = 36 + line*len(self.active)
        x = at + 14 if at + width+20 < self.area.right() else at-width-14
        y = min(self.area.top()+10, self.area.bottom()-height)
        p.setPen(NO_PEN)
        p.setBrush(tint(INK, 242))
        p.drawRoundedRect(QRectF(x, y, width, height), 8, 8)
        p.setFont(font(15, True, True))
        p.setPen(QColor("white"))
        p.drawText(QPointF(x+14, y+24), sample_time(self.index))
        for j, i in enumerate(self.active):
            cy = y+30+(j+.5)*line
            p.setPen(NO_PEN)
            p.setBrush(QColor(COLORS[i]))
            p.drawEllipse(QPointF(x+18, cy), 4, 4)
            p.setPen(QColor("white"))
            p.setFont(font(14))
            p.drawText(QRectF(x+31, cy-12, 90, 24), ALIGN.AlignVCenter, fixture.CHANNELS[i])
            p.setFont(font(15, True, True))
            p.drawText(QRectF(x+106, cy-12, 74, 24), ALIGN.AlignVCenter | ALIGN.AlignRight,
                       f"{self.data[i][self.index]:.1f} °C")


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("设备温度监测")
        self.setWindowIcon(QIcon(glyph("logo", 36)))
        self.resize(1180, 760)
        self.setMinimumSize(880, 560)
        self.calendar = Calendar(self)
        self.calendar.chosen.connect(self.set_day)
        body = QWidget()
        body.setObjectName("body")
        body.setStyleSheet("#body {background: white}")
        self.setCentralWidget(body)
        root = QVBoxLayout(body)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addLayout(self.header())
        root.addWidget(rule())
        root.addLayout(self.plot_controls())
        self.plot = Plot()
        canvas = QHBoxLayout()
        canvas.setContentsMargins(PAD, 0, PAD, 20)
        canvas.addWidget(self.plot)
        root.addLayout(canvas, 1)
        root.addWidget(rule())
        root.addWidget(self.channel_panel())
        self.set_day(fixture.DEFAULT_DATE)
        body.setFocus()

    def header(self):
        layout = QHBoxLayout()
        layout.setContentsMargins(PAD, 18, PAD, 18)
        layout.setSpacing(12)
        logo = QLabel()
        logo.setPixmap(glyph("logo", 36))
        layout.addWidget(logo)
        layout.addWidget(label("设备温度监测", 22, True))
        layout.addStretch()
        group = QHBoxLayout()
        group.setSpacing(0)
        self.prev = button(icon="prev")
        self.prev.setToolTip("前一天")
        self.prev.clicked.connect(lambda: self.set_day(self.day-timedelta(days=1)))
        self.next = button(icon="next")
        self.next.setToolTip("后一天")
        self.next.clicked.connect(lambda: self.set_day(self.day+timedelta(days=1)))
        self.date_button = button(icon="calendar", text=" ")
        self.date_button.setFixedWidth(232)
        self.date_button.setFont(font(15))
        self.date_button.clicked.connect(self.open_calendar)
        self.prev.setStyleSheet(BUTTON_STYLE + "QPushButton {border-top-right-radius:0; border-bottom-right-radius:0; padding:0}")
        self.next.setStyleSheet(BUTTON_STYLE + "QPushButton {border-top-left-radius:0; border-bottom-left-radius:0; padding:0}")
        self.date_button.setStyleSheet(BUTTON_STYLE + "QPushButton {border-radius:0; border-left:0; border-right:0;}")
        group.addWidget(self.prev)
        group.addWidget(self.date_button)
        group.addWidget(self.next)
        layout.addLayout(group)
        today = button("今天")
        today.setFixedWidth(64)
        today.clicked.connect(lambda: self.set_day(date.today()))
        layout.addWidget(today)
        return layout

    def plot_controls(self):
        layout = QHBoxLayout()
        layout.setContentsMargins(PAD, 20, PAD, 10)
        layout.setSpacing(18)
        layout.addWidget(label("温度 (°C)", 15, True))
        layout.addWidget(rule(True))
        self.legend = Legend()
        layout.addWidget(self.legend, 1)
        self.periods = QButtonGroup(self)
        switch = QFrame()
        switch.setStyleSheet("QFrame {background:#EFF3F8; border-radius:7px}")
        row = QHBoxLayout(switch)
        row.setContentsMargins(3, 3, 3, 3)
        row.setSpacing(2)
        for i, text in enumerate(("全天", "上午", "下午")):
            b = button(text, height=29)
            b.setFixedWidth(55)
            b.setCheckable(True)
            b.setChecked(i == 0)
            b.setStyleSheet(f"""
                QPushButton {{background:transparent; color:{MUTED}; border:1px solid transparent; border-radius:5px}}
                QPushButton:hover {{color:{ACCENT}}}
                QPushButton:checked {{background:white; border:1px solid #DCE4EF; color:{ACCENT}; font-weight:bold}}
                QPushButton:focus {{border-color:{ACCENT}}}
            """)
            row.addWidget(b)
            self.periods.addButton(b, i)
        self.periods.idClicked.connect(self.update_chart)
        layout.addWidget(switch)
        return layout

    def channel_panel(self):
        panel = QFrame()
        panel.setObjectName("channels")
        panel.setStyleSheet(f"#channels {{background: {PAPER}}}")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(PAD, 16, PAD, 24)
        layout.setSpacing(12)
        bar = QHBoxLayout()
        bar.setSpacing(10)
        bar.addWidget(label("通道选择", 17, True))
        self.count = label("", 13, color=MUTED)
        bar.addWidget(self.count)
        bar.addSpacing(4)
        self.all = button("全选", flat=True, height=30)
        self.none = button("清空", flat=True, height=30)
        self.all.clicked.connect(lambda: self.toggle_all(True))
        self.none.clicked.connect(lambda: self.toggle_all(False))
        bar.addWidget(self.all)
        bar.addWidget(rule(True))
        bar.addWidget(self.none)
        bar.addStretch()
        clock = QLabel()
        clock.setPixmap(glyph("clock", 17))
        bar.addWidget(clock)
        bar.addWidget(label("最新温度", 14, color=MUTED))
        time = label(sample_time(-1), 15)
        time.setFont(font(15, True, True))
        bar.addWidget(time)
        layout.addLayout(bar)
        row = QHBoxLayout()
        row.setSpacing(GRID_GAP)
        self.channels = []
        for i, name in enumerate(fixture.CHANNELS):
            b = Channel(i, name)
            b.clicked.connect(self.update_chart)
            self.channels.append(b)
            row.addWidget(b, 1)
        layout.addLayout(row)
        return panel

    def toggle_all(self, state):
        for b in self.channels:
            b.setChecked(state)
        self.update_chart()

    def set_day(self, day):
        self.day = day
        self.prev.setEnabled(day > date.min)
        self.next.setEnabled(day < date.max)
        self.date_button.setText(f"  {day.year}年{day.month}月{day.day}日   周{WEEK[day.weekday()]}")
        self.data = [fixture.series(day, name) for name in fixture.CHANNELS]
        for b, readings in zip(self.channels, self.data):
            b.set_value(readings[-1])
        self.update_chart()

    def open_calendar(self):
        self.calendar.open_at(self.date_button, self.day)

    def update_chart(self):
        active = [i for i, b in enumerate(self.channels) if b.isChecked()]
        self.count.setText(f"已选 {len(active)} / {len(self.channels)}")
        self.none.setEnabled(bool(active))
        self.all.setEnabled(len(active) < len(self.channels))
        self.legend.active = active
        self.legend.update()
        self.plot.refresh(self.data, active, self.periods.checkedId())


def create_window():
    return Window()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = create_window()
    window.show()
    sys.exit(app.exec())

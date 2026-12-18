"""Local, single-day temperature viewer."""
import calendar
import sys
from datetime import date, timedelta
from math import ceil, cos, floor, pi, sin

from PyQt6.QtCore import Qt, QPoint, QPointF, QRectF
from PyQt6.QtGui import (
    QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
)
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QGridLayout, QHBoxLayout, QLabel,
    QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)

from fixture import CHANNELS, DEFAULT_DATE, HOURS, series


class Theme:
    def __init__(self, dark):
        def tone(light, night):
            return QColor(night if dark else light)

        self.background = tone("#f3f6fb", "#10151f")
        self.paper = tone("#ffffff", "#1b2330")
        self.ink = tone("#15233c", "#f2f5ff")
        self.text = tone("#354562", "#dde5f4")
        self.muted = tone("#61718b", "#acbad0")
        self.stroke = tone("#dce3ed", "#38445a")
        self.grid = tone("#dce4ee", "#3a4659")
        self.grey = tone("#9cabc0", "#8092ab")
        self.blue = tone("#2264ee", "#78a7ff")
        self.over = tone("#eff4fc", "#2d3a50")
        self.mark = QColor("#ffffff")
        self.accent = QColor("#2364ec")
        self.colors = [
            self.blue, tone("#ee7925", "#ffa255"), tone("#0ba68d", "#3ad3b6"),
            tone("#8755d9", "#ba99ff"), tone("#dc4569", "#ff83a6"),
            tone("#0587b9", "#67d4f9"),
        ]


def fade(color, alpha):
    c = QColor(color)
    c.setAlpha(alpha)
    return c


def font(px, bold=False, numeric=False):
    f = QFont("Segoe UI" if numeric else "Microsoft YaHei UI")
    f.setPixelSize(px)
    if bold:
        f.setWeight(QFont.Weight.DemiBold if numeric else QFont.Weight.Bold)
    return f


def paint(widget):
    p = QPainter(widget)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    return p


def box(p, r, radius, fill, edge=None, width=1):
    p.setPen(QPen(edge, width) if edge else Qt.PenStyle.NoPen)
    p.setBrush(fill)
    p.drawRoundedRect(r, radius, radius)


def line(p, color, width, *points):
    path = QPainterPath(QPointF(*points[0]))
    for point in points[1:]:
        path.lineTo(*point)
    stroke = QPen(color, width)
    stroke.setCapStyle(Qt.PenCapStyle.RoundCap)
    stroke.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.strokePath(path, stroke)
    return path


def label(p, rect, s, color, f, align=Qt.AlignmentFlag.AlignLeft):
    p.setFont(f)
    p.setPen(color)
    p.drawText(rect, align | Qt.AlignmentFlag.AlignVCenter, s)


CENTER = Qt.AlignmentFlag.AlignHCenter
RIGHT = Qt.AlignmentFlag.AlignRight


def glyph(p, name, x, y, color):
    p.save()
    p.translate(x, y)
    p.setPen(QPen(color, 1.65))
    p.setBrush(Qt.BrushStyle.NoBrush)
    if name == "calendar":
        p.drawRoundedRect(QRectF(-8, -7, 16, 15), 2.5, 2.5)
        line(p, color, 1.55, (-8, -2.3), (8, -2.3))
        for dx in [-4, 4]:
            line(p, color, 1.8, (dx, -9), (dx, -5.5))
        for dx in [-4, 0, 4]:
            for dy in [1, 4.6]:
                p.drawPoint(QPointF(dx, dy))
    elif name == "clock":
        p.drawEllipse(QPointF(), 7, 7)
        line(p, color, 1.5, (0, -4), (0, 0), (3, 1.7))
    elif name == "plot":
        line(p, color, 1.9, (-8, -8), (-8, 8), (9, 8))
        line(p, color, 2, (-4.5, 2), (0, -3), (3.5, 0), (9, -6))
    elif name == "down":
        line(p, color, 1.6, (-4, -1.5), (0, 2.5), (4, -1.5))
    else:
        if name.startswith("left"):
            p.scale(-1, 1)
        for dx in ([-3, 3] if name.endswith("2") else [0]):
            line(p, color, 1.8, (dx-2, -4.5), (dx+2.5, 0), (dx-2, 4.5))
    p.restore()


def logo(t):
    pix = QPixmap(96, 96)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(2.4, 2.4)
    g = QLinearGradient(0, 0, 32, 40)
    g.setColorAt(0, t.accent.lighter(130))
    g.setColorAt(1, t.accent.darker(108))
    box(p, QRectF(0, 0, 40, 40), 11, g)
    line(p, t.mark, 2.8, (6, 21), (12, 21), (16.5, 10.5),
         (22.5, 29), (27, 18), (33, 18))
    p.end()
    return pix


def date_text(day):
    return f"{day.year}年{day.month}月{day.day}日   周{'一二三四五六日'[day.weekday()]}"


class ToolButton(QPushButton):
    def __init__(self, theme, icon, name, callback):
        super().__init__()
        self.theme = theme
        self.icon_name = icon
        self.setAccessibleName(name)
        self.setToolTip(name)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(34, 34)
        self.clicked.connect(callback)
        self.setAutoDefault(False)
        self.opened = False

    def paintEvent(self, event):
        t = self.theme
        p = paint(self)
        w, h = self.width(), self.height()
        active = (self.underMouse() or self.isDown() or self.opened) and self.isEnabled()
        if active or self.hasFocus():
            box(p, QRectF(1, 1, w-2, h-2), 6, t.over,
                t.blue if self.hasFocus() else None)
        if self.icon_name == "calendar":
            glyph(p, "calendar", 20, h/2, t.blue)
            label(p, QRectF(34, 0, w-60, h), self.text(), t.ink, font(14, True), CENTER)
            glyph(p, "down", w-16, h/2, t.muted)
        else:
            c = t.blue if active else t.text
            glyph(p, self.icon_name, w/2, h/2, c if self.isEnabled() else t.grey)


class DateBar(QWidget):
    def __init__(self, owner):
        super().__init__()
        self.theme = owner.theme
        self.setFixedSize(306, 40)
        row = QHBoxLayout(self)
        row.setContentsMargins(3, 3, 3, 3)
        row.setSpacing(4)
        self.before = ToolButton(self.theme, "left", "前一天", lambda: owner.step(-1))
        self.pick = ToolButton(self.theme, "calendar", "选择日期", owner.open_calendar)
        self.pick.setFixedWidth(224)
        self.after = ToolButton(self.theme, "right", "后一天", lambda: owner.step(1))
        for button in (self.before, self.pick, self.after):
            row.addWidget(button)

    def refresh(self, day):
        self.pick.setText(date_text(day))
        self.pick.setAccessibleName("选择日期 " + self.pick.text())
        self.before.setEnabled(day > date.min)
        self.after.setEnabled(day < date.max)

    def paintEvent(self, event):
        t = self.theme
        p = paint(self)
        box(p, QRectF(.5, .5, self.width()-1, self.height()-1), 8, t.paper,
            t.blue if self.pick.opened else t.stroke)
        for x in (39, self.width()-39):
            p.fillRect(x, 10, 1, 20, t.stroke)


class DayButton(QPushButton):
    def __init__(self, popup):
        super().__init__()
        self.popup = popup
        self.setFixedSize(40, 38)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.clicked.connect(lambda: popup.select_day(self.day))

    def keyPressEvent(self, event):
        self.popup.keyPressEvent(event)

    def paintEvent(self, event):
        if self.day is None:
            return
        t = self.popup.theme
        p = paint(self)
        selected = self.day == self.popup.selected
        c = t.text if self.day.month == self.popup.month.month else t.grey
        if self.underMouse() or self.hasFocus() or selected:
            box(p, QRectF(3, 2, 34, 34), 17, t.accent if selected else t.over,
                t.blue if self.hasFocus() and not selected else None)
        label(p, QRectF(self.rect()), self.text(), t.mark if selected else c,
              font(15, selected, True), CENTER)


class CalendarPopup(QWidget):
    def __init__(self, owner):
        super().__init__(owner, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAccessibleName("选择日期")
        self.owner = owner
        self.theme = t = owner.theme
        self.setFixedSize(324, 348)
        column = QVBoxLayout(self)
        column.setContentsMargins(22, 18, 22, 22)
        column.setSpacing(0)
        head = QHBoxLayout()
        head.setSpacing(2)
        self.nav = []
        for delta, icon, title in [(-12, "left2", "上一年"), (-1, "left", "上个月"),
                                   (1, "right", "下个月"), (12, "right2", "下一年")]:
            if delta == 1:
                self.title = QLabel()
                self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
                self.title.setFont(font(16, True))
                self.title.setStyleSheet(f"color:{t.ink.name()}")
                head.addWidget(self.title, 1)
            button = ToolButton(t, icon, title, lambda _, d=delta: self.turn(d))
            head.addWidget(button)
            self.nav.append((button, delta))
        column.addLayout(head)
        column.addSpacing(10)
        grid = QGridLayout()
        grid.setSpacing(0)
        for i, text in enumerate("一二三四五六日"):
            title = QLabel(text)
            title.setFont(font(13))
            title.setStyleSheet(f"color:{t.muted.name()}")
            title.setFixedHeight(36)
            title.setAlignment(Qt.AlignmentFlag.AlignCenter)
            grid.addWidget(title, 0, i)
        self.buttons = []
        for n in range(42):
            button = DayButton(self)
            grid.addWidget(button, 1+n//7, n % 7)
            self.buttons.append(button)
        column.addLayout(grid)

    def display(self):
        self.selected = self.owner.day
        self.show_month(self.selected)
        bar = self.owner.bar
        pt = bar.mapToGlobal(QPoint(bar.width()-self.width()+7, bar.height()+1))
        screen = bar.screen().availableGeometry()
        if pt.y()+self.height() > screen.bottom() and screen.height() >= self.owner.height():
            pt.setY(bar.mapToGlobal(QPoint(0, 0)).y()-self.height()-1)
        if screen.width() >= self.owner.width():
            pt.setX(max(screen.left(), min(pt.x(), screen.right()-self.width()+1)))
        self.move(pt)
        bar.pick.opened = True
        bar.update()
        self.show()
        self.setFocus()

    def show_month(self, target):
        self.month = target.replace(day=1)
        self.title.setText(f"{target.year}年{target.month}月")
        first = self.month.toordinal() - self.month.weekday()
        for i, button in enumerate(self.buttons):
            valid = 1 <= first+i <= date.max.toordinal()
            day = date.fromordinal(first+i) if valid else None
            button.day = day
            button.setEnabled(valid)
            button.setText(str(day.day) if day else "")
            button.setAccessibleName(date_text(day) if day else "")
            button.update()
        for button, delta in self.nav:
            button.setEnabled(0 <= self.month_index()+delta < 9999*12)

    def month_index(self):
        return (self.month.year-1)*12 + self.month.month-1

    def turn(self, delta):
        year, month = divmod(self.month_index()+delta, 12)
        if 0 <= year < 9999:
            self.show_month(date(year+1, month+1, 1))

    def select_day(self, day):
        self.close()
        self.owner.set_day(day)

    def hideEvent(self, event):
        self.owner.bar.pick.opened = False
        self.owner.bar.update()
        super().hideEvent(event)

    def keyPressEvent(self, event):
        key = event.key()
        K = Qt.Key
        shifts = {K.Key_Left: -1, K.Key_Right: 1, K.Key_Up: -7, K.Key_Down: 7}
        current = self.focusWidget()
        day = current.day if isinstance(current, DayButton) else self.selected
        if day.month != self.month.month or day.year != self.month.year:
            day = self.month
        if key == K.Key_Escape:
            self.close()
        elif key in (K.Key_Enter, K.Key_Return, K.Key_Space):
            self.select_day(day)
        elif key in shifts or key in (K.Key_PageDown, K.Key_PageUp):
            if key in shifts:
                index = max(1, min(date.max.toordinal(), day.toordinal()+shifts[key]))
                day = date.fromordinal(index)
            else:
                self.turn(1 if key == K.Key_PageDown else -1)
                last = calendar.monthrange(self.month.year, self.month.month)[1]
                day = self.month.replace(day=min(day.day, last))
            self.show_month(day)
            self.buttons[self.month.weekday()+day.day-1].setFocus()
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event):
        p = paint(self)
        t = self.theme
        for i in range(1, 8):
            box(p, QRectF(8-i, 10-i, self.width()-16+i*2, self.height()-18+i*2),
                11+i, fade(QColor("#162c52"), 4+i))
        box(p, QRectF(7.5, 6.5, self.width()-15, self.height()-16), 12, t.paper, t.stroke)
        p.fillRect(22, 57, self.width()-44, 1, t.stroke)


def clock_text(index):
    hour, minute = divmod(round(HOURS[index]*60), 60)
    return f"{hour:02d}:{minute:02d}"


def marker(p, x, y, index, theme, hollow=False):
    """Keep the same symbol in the series key, detail view and plot."""
    color = theme.colors[index]
    shape = QPainterPath()
    if index == 0:
        shape.addEllipse(QPointF(x, y), 3.5, 3.5)
    else:
        sides, angle = [(4, 0), (3, -pi/2), (4, pi/4), (3, pi/2), (6, 0)][index-1]
        radius = 4.5 if sides <= 4 else 4
        for n in range(sides):
            a = angle + 2*pi*n/sides
            pt = QPointF(x + radius*cos(a), y + radius*sin(a))
            if n == 0:
                shape.moveTo(pt)
            else:
                shape.lineTo(pt)
        shape.closeSubpath()
    pen = QPen(color, 2)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    if not hollow:
        rim = QPen(theme.paper, 5)
        rim.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.strokePath(shape, rim)
    p.fillPath(shape, theme.paper if hollow else color)
    p.strokePath(shape, pen)


def panel(p, w, h, t, edge=None, tint=None):
    r = QRectF(1, 1, w-2, h-4)
    box(p, r.translated(0, 2), 13, fade(t.muted, 12))
    box(p, r, 13, t.paper, edge or t.stroke, 1.6 if edge else 1)
    if tint:
        box(p, r, 13, tint)


class Trend(QWidget):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.theme = owner.theme
        self.sample = None
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("温度趋势，按左右方向键逐点查看")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def plot_rect(self):
        return QRectF(64, 93, self.width()-106, self.height()-148)

    def header(self, p, active):
        t, w = self.theme, self.width()
        glyph(p, "plot", 34, 34, t.blue)
        label(p, QRectF(53, 15, 90, 38), "温度趋势", t.ink, font(18, True))
        glyph(p, "clock", w-144, 34, t.muted)
        label(p, QRectF(w-130, 15, 106, 38), "采样间隔 5 分钟", t.muted, font(14), RIGHT)
        if active:
            p.fillRect(146, 25, 1, 18, t.stroke)
        compact = (len(active) == 6 and w < 1000)
        x = 158 if compact else 168
        length = 16 if compact else 22
        for i in active:
            c = t.colors[i]
            line(p, c, 2.5, (x, 34), (x+length, 34))
            marker(p, x+length/2, 34, i, t, hollow=True)
            label(p, QRectF(x+length+8, 15, 78, 38), CHANNELS[i], t.text, font(14))
            x += length + 8 + 14*len(CHANNELS[i]) + (11 if compact else 23)

    def paintEvent(self, event):
        p = paint(self)
        t = self.theme
        panel(p, self.width(), self.height(), t,
              t.blue if self.hasFocus() and self.sample is not None else None)
        active = self.owner.active()
        self.header(p, active)
        area = self.plot_rect()
        if not active:
            label(p, area, "请勾选下方通道查看温度曲线", t.muted, font(16), CENTER)
            return
        values = self.owner.readings
        low = min(min(values[i]) for i in active)
        high = max(max(values[i]) for i in active)
        step = 5 if high-low < 35 else 10
        low = step*floor((low-1)/step)
        high = step*ceil((high+1)/step)

        def pos_y(value):
            return area.top() + (high-value)*area.height()/(high-low)

        def pos_x(hours):
            return area.left() + hours*area.width()/24

        # The midnight boundary closes the axis, not the measured series.
        ticks = font(13, numeric=True)
        for hour in range(0, 25, 2):
            x = pos_x(hour)
            p.fillRect(QRectF(round(x), area.top(), 1, area.height()), fade(t.grid, 120))
            label(p, QRectF(x-27, area.bottom()+10, 54, 28),
                  f"{hour:02d}:00", t.muted, ticks, CENTER)
        label(p, QRectF(5, area.top()-39, 44, 22), "°C", t.muted, font(14, True, True), RIGHT)
        for value in range(low, high+1, step):
            y = pos_y(value)
            label(p, QRectF(5, y-12, 44, 24), str(value), t.muted, ticks, RIGHT)
            pen = QPen(t.grid, 1)
            if value != low:
                pen.setDashPattern([4, 4])
            p.setPen(pen)
            p.drawLine(QPointF(area.left(), round(y)+.5), QPointF(area.right(), round(y)+.5))

        curves = {}
        for i in active:
            path = QPainterPath()
            for k, (hour, value) in enumerate(zip(HOURS, values[i])):
                if k == 0:
                    path.moveTo(pos_x(hour), pos_y(value))
                else:
                    path.lineTo(pos_x(hour), pos_y(value))
            curves[i] = path
            if len(active) <= 2:
                wash = QPainterPath(path)
                wash.lineTo(pos_x(HOURS[-1]), area.bottom())
                wash.lineTo(area.bottomLeft())
                wash.closeSubpath()
                gradient = QLinearGradient(area.topLeft(), area.bottomLeft())
                gradient.setColorAt(0, fade(t.colors[i], 28 if len(active) == 1 else 16))
                gradient.setColorAt(1, fade(t.colors[i], 1))
                p.fillPath(wash, gradient)
        for i in reversed(active):
            pen = QPen(t.colors[i], 2.6 if len(active) < 4 else 2.1)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.strokePath(curves[i], pen)
            end = curves[i].currentPosition()
            marker(p, end.x(), end.y(), i, t)

        if self.sample is not None:
            x = pos_x(HOURS[self.sample])
            p.setPen(QPen(t.grey, 1.3, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(x, area.top()), QPointF(x, area.bottom()))
            for i in active:
                marker(p, x, pos_y(values[i][self.sample]), i, t)
            self.detail(p, active, x, area)

    def detail(self, p, active, x, area):
        t = self.theme
        left = x + 16 if x + 208 < area.right() else x-206
        top = area.top()+5
        r = QRectF(left, top, 190, 49+len(active)*27)
        box(p, r.translated(0, 3), 10, fade(t.muted, 28))
        box(p, r, 10, t.paper, t.stroke)
        label(p, QRectF(left+15, top+5, 120, 28), clock_text(self.sample), t.ink,
              font(15, True, True))
        for row, i in enumerate(active):
            y = top+48+27*row
            marker(p, left+19, y, i, t)
            label(p, QRectF(left+32, y-12, 85, 24), CHANNELS[i], t.text, font(14))
            label(p, QRectF(left+103, y-12, 72, 24),
                  f"{self.owner.readings[i][self.sample]:.1f} °C",
                  t.ink, font(15, True, True), RIGHT)

    def inspect(self, index):
        if index != self.sample:
            self.sample = index
            if index is not None:
                self.setAccessibleDescription(clock_text(index) + " " + "，".join(
                    f"{CHANNELS[i]} {self.owner.readings[i][index]:.1f} °C"
                    for i in self.owner.active()))
            else:
                self.setAccessibleDescription("")
            self.update()

    def mouseMoveEvent(self, event):
        area = self.plot_rect()
        if area.contains(event.position()) and self.owner.active():
            self.setCursor(Qt.CursorShape.CrossCursor)
            ratio = (event.position().x()-area.left())/area.width()
            self.inspect(min(len(HOURS)-1, round(ratio*len(HOURS))))
        else:
            self.unsetCursor()
            self.inspect(None)

    def leaveEvent(self, event):
        self.inspect(None)

    def focusOutEvent(self, event):
        self.inspect(None)
        super().focusOutEvent(event)

    def keyPressEvent(self, event):
        key = event.key()
        K = Qt.Key
        if key == K.Key_Escape:
            self.inspect(None)
        elif key in (K.Key_Right, K.Key_Left, K.Key_Home, K.Key_End) and self.owner.active():
            last = len(HOURS)-1
            if key == K.Key_Home or (self.sample is None and key == K.Key_Right):
                self.inspect(0)
            elif key == K.Key_End or self.sample is None:
                self.inspect(last)
            else:
                self.inspect(max(0, min(last, self.sample+(1 if key == K.Key_Right else -1))))
        else:
            super().keyPressEvent(event)


class Channel(QCheckBox):
    def __init__(self, owner, index):
        super().__init__(CHANNELS[index])
        self.owner = owner
        self.index = index
        self.setChecked(index < 2)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self.toggled.connect(owner.refresh)

    def hitButton(self, point):
        return self.rect().contains(point)

    def paintEvent(self, event):
        p = paint(self)
        t = self.owner.theme
        w, h = self.width(), self.height()
        small = w < 164
        left = 14 if small else 18
        active = self.isChecked()
        color = t.colors[self.index]
        edge = color if active else t.grey if self.underMouse() else None
        tint = fade(color, 22 if self.underMouse() else 12) if active else None
        panel(p, w, h, t, edge, tint)
        y = round(h*.265)
        r = QRectF(left, y-9, 18, 18)
        if active:
            box(p, r, 5, color)
            line(p, t.mark, 2.1, (left+4.5, y), (left+8, y+3.5), (left+14, y-3.5))
        else:
            box(p, r.adjusted(.75, .75, -.75, -.75), 4, t.paper, t.grey, 1.5)
        if self.hasFocus():
            box(p, r.adjusted(-3, -3, 3, 3), 7, Qt.BrushStyle.NoBrush, t.blue)
        label(p, QRectF(left+27, y-16, w-left-30, 32), self.text(),
              t.ink if active else t.text, font(15, True))

        values = self.owner.readings[self.index]
        value = f"{values[-1]:.1f}"
        temp_font = font(25 if small else 29, True, True)
        y = h*.665
        label(p, QRectF(left-1, y-22, 78, 44), value, t.ink if active else t.muted, temp_font)
        right = left + p.fontMetrics().horizontalAdvance(value) + 3
        label(p, QRectF(right, y-9, 22, 24), "°C", t.muted, font(15, True, True))
        start = right + 26
        end = w-left
        if end-start >= 28:
            recent = values[-25:]
            low, high = min(recent), max(recent)
            points = [(start+(end-start)*k/24, y+11-22*(v-low)/max(.1, high-low))
                      for k, v in enumerate(recent)]
            c = color if active else t.grey
            path = line(p, c, 1.8, *points)
            path.lineTo(end, y+15)
            path.lineTo(start, y+15)
            g = QLinearGradient(0, y-11, 0, y+15)
            g.setColorAt(0, fade(c, 45))
            g.setColorAt(1, fade(c, 1))
            p.fillPath(path, g)


class ChannelHeading(QWidget):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.setFixedHeight(34)

    def paintEvent(self, event):
        t = self.owner.theme
        p = paint(self)
        w = self.width()
        label(p, QRectF(2, 0, 94, 34), "监测通道", t.ink, font(18, True))
        label(p, QRectF(89, 1, 90, 34), f"已选 {len(self.owner.active())} / 6", t.muted, font(14))
        label(p, QRectF(w-166, 0, 164, 34), "最新温度  ·  "+clock_text(-1), t.muted, font(14), RIGHT)


class TemperatureWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("设备温度监测")
        self.setMinimumSize(942, 620)
        self.resize(1180, 760)
        self.setFont(font(14))
        self.theme = t = Theme(self.palette().window().color().lightness() < 128)
        self.day = DEFAULT_DATE
        self.readings = []
        self.popup = None
        self.header = QHBoxLayout()
        self.header.setContentsMargins(28, 0, 28, 0)
        self.header.setSpacing(12)
        brand = logo(t)
        self.setWindowIcon(QIcon(brand))
        mark = QLabel()
        mark.setPixmap(brand.scaled(40, 40, Qt.AspectRatioMode.KeepAspectRatio,
                                    Qt.TransformationMode.SmoothTransformation))
        self.header.addWidget(mark)
        title = QLabel(self.windowTitle())
        title.setFont(font(22, True))
        title.setStyleSheet(f"color:{t.ink.name()}")
        self.header.addWidget(title)
        self.header.addStretch()
        self.bar = DateBar(self)
        self.header.addWidget(self.bar)
        top = QWidget()
        top.setLayout(self.header)
        top.setFixedHeight(80)

        self.trend = Trend(self)
        self.heading = ChannelHeading(self)
        self.channels = [Channel(self, i) for i in range(len(CHANNELS))]
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        for channel in self.channels:
            row.addWidget(channel, 1)
        self.choices = QWidget()
        self.choices.setLayout(row)
        self.body = QVBoxLayout()
        self.body.setSpacing(0)
        self.body.addWidget(self.trend, 1)
        self.body.addSpacing(16)
        self.body.addWidget(self.heading)
        self.body.addSpacing(10)
        self.body.addWidget(self.choices)
        layout = QVBoxLayout(self)
        layout.setSpacing(0)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(top)
        layout.addLayout(self.body, 1)
        self.set_day(self.day)
        self.trend.setFocus()

    def resizeEvent(self, event):
        margin = 20 if self.width() < 1040 else 26
        self.header.setContentsMargins(margin+2, 0, margin+2, 0)
        self.body.setContentsMargins(margin, 20, margin, 22)
        self.choices.setFixedHeight(max(98, min(125, round(self.height()*.15))))
        super().resizeEvent(event)

    def paintEvent(self, event):
        p = paint(self)
        p.fillRect(self.rect(), self.theme.background)
        p.fillRect(0, 0, self.width(), 79, self.theme.paper)
        p.fillRect(0, 79, self.width(), 1, self.theme.stroke)

    def active(self):
        return [c.index for c in self.channels if c.isChecked()]

    def refresh(self):
        self.trend.inspect(None)
        self.trend.update()
        self.heading.update()

    def set_day(self, day):
        self.day = day
        self.bar.refresh(day)
        self.readings = [series(day, name) for name in CHANNELS]
        for channel, data in zip(self.channels, self.readings):
            text = f"{channel.text()}  {clock_text(-1)}  {data[-1]:.1f} °C"
            channel.setAccessibleDescription(text)
            channel.setToolTip(text+"\n小图显示最近 2 小时的温度变化")
            channel.update()
        self.refresh()

    def step(self, delta):
        self.set_day(self.day + timedelta(days=delta))

    def open_calendar(self):
        if self.popup is None:
            self.popup = CalendarPopup(self)
        self.popup.display()


def create_window():
    return TemperatureWindow()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = create_window()
    window.show()
    sys.exit(app.exec())

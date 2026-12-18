"""Local viewer for the daily temperature samples in fixture.py."""
import sys
from datetime import date, timedelta

from PyQt6.QtCore import Qt, QPointF, QRectF, QEvent, QDate
from PyQt6.QtGui import (
    QColor, QFont, QPainter, QPainterPath, QPen, QLinearGradient,
    QIcon, QPixmap, QKeySequence, QShortcut
)
from PyQt6.QtWidgets import (
    QApplication, QWidget, QHBoxLayout, QVBoxLayout, QLabel, QAbstractButton,
    QGraphicsDropShadowEffect, QSizePolicy, QFrame
)
from fixture import CHANNELS, DEFAULT_DATE, HOURS, series


INK = "#17253D"
MUTED = "#62718A"
EDGE = "#DFE6EF"
BLUE = "#2866EA"
COLORS = (BLUE, "#F47B22", "#02A380", "#8A60DF", "#DE4F78", "#009FC6")
VALUE_COLORS = ("#225DD6", "#D65C0B", "#008365", "#7548CD", "#C63C64", "#007B9F")
WEEK = "一二三四五六日"
ALIGN = Qt.AlignmentFlag
LEFT = ALIGN.AlignVCenter | ALIGN.AlignLeft
CENTER = ALIGN.AlignCenter
KEY = Qt.Key
NO_PEN = Qt.PenStyle.NoPen
NO_FILL = Qt.BrushStyle.NoBrush


def font(px, bold=False, digits=False):
    f = QFont("Segoe UI" if digits else "Microsoft YaHei UI")
    f.setPixelSize(px)
    if bold:
        f.setWeight(QFont.Weight.DemiBold if digits else QFont.Weight.Bold)
    return f


def tint(color, amount):
    c = QColor(color)
    c.setAlpha(amount)
    return c


def painter(surface):
    p = QPainter(surface)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    return p


def rounded(p, rect, radius, bg, edge=None, thickness=1):
    p.setBrush(QColor(bg) if isinstance(bg, str) else bg)
    p.setPen(QPen(QColor(edge), thickness) if edge else NO_PEN)
    p.drawRoundedRect(rect, radius, radius)


def label(p, rect, text, face, color=INK, align=LEFT):
    p.setFont(face)
    p.setPen(QColor(color))
    p.drawText(rect, align, text)


def stroke(color, width):
    return QPen(QColor(color), width, Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


def draw_icon(p, name, x, y, size, color):
    p.save()
    p.translate(x - size / 2, y - size / 2)
    p.scale(size / 24, size / 24)
    p.setPen(stroke(color, 1.9))
    p.setBrush(NO_FILL)
    if name == "clock":
        p.drawEllipse(QPointF(12, 12), 9.3, 9.3)
        p.drawPolyline(QPointF(12, 6.5), QPointF(12, 12), QPointF(16, 14.5))
    elif name == "date":
        p.drawRoundedRect(QRectF(2.6, 4.5, 18.8, 16.8), 3, 3)
        p.drawLine(3, 10, 21, 10)
        for i in (7, 17):
            p.drawLine(i, 2, i, 7)
    elif name == "check":
        p.setPen(stroke(color, 3))
        p.drawPolyline(QPointF(5, 12), QPointF(10, 17), QPointF(19, 7))
    else:
        p.translate(12, 12)
        p.rotate(90 if name == "down" else 180 if "left" in name else 0)
        for shift in (-3.2, 3.2) if name.startswith("double") else (0,):
            p.drawPolyline(QPointF(shift-3, -6), QPointF(shift+3, 0), QPointF(shift-3, 6))
    p.restore()


def logo(size):
    image = QPixmap(size, size)
    image.fill(Qt.GlobalColor.transparent)
    p = painter(image)
    p.scale(size / 40, size / 40)
    gradient = QLinearGradient(0, 0, 34, 40)
    gradient.setColorAt(0, QColor("#4089FF"))
    gradient.setColorAt(1, QColor("#2057DE"))
    rounded(p, QRectF(0, 0, 40, 40), 11, gradient)
    p.setPen(stroke("#FFFFFF", 2.8))
    p.setBrush(NO_FILL)
    p.drawPolyline(*(QPointF(x, y) for x, y in [
        (6, 21), (12, 21), (17, 10), (23, 30), (28, 18), (34, 18)
    ]))
    p.end()
    return image


def text_widget(value, size, bold=False, color=INK):
    w = QLabel(value)
    w.setFont(font(size, bold))
    w.setStyleSheet(f"color:{color}; background:transparent")
    return w


def shadow(widget, blur=12, dy=3, opacity=14):
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setOffset(0, dy)
    effect.setColor(tint("#20385D", opacity))
    widget.setGraphicsEffect(effect)


class Button(QAbstractButton):
    def __init__(self, name, icon=None):
        super().__init__()
        self.icon_name = icon
        self.setText(name)
        self.setAccessibleName(name)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFixedSize(44 if icon else 52, 34)
        self.setFont(font(15))

    def paintEvent(self, event):
        p = painter(self)
        hot = self.underMouse() and self.isEnabled()
        if hot or self.hasFocus():
            rounded(p, QRectF(self.rect()).adjusted(2, 1, -2, -1), 6,
                    "#EDF4FF", BLUE if self.hasFocus() else None)
        color = (BLUE if hot or not self.icon_name else "#384962") if self.isEnabled() else "#ADB9CA"
        if self.icon_name:
            draw_icon(p, self.icon_name, self.width()/2, self.height()/2, 19, color)
        else:
            label(p, QRectF(self.rect()), self.text(), self.font(), color, CENTER)


class DateButton(Button):
    active = False

    def __init__(self):
        super().__init__("选择日期")
        self.setFixedSize(210, 38)

    def set_day(self, day):
        self.day = day
        self.setText(day.isoformat())
        self.setAccessibleName("选择日期 " + self.text())
        self.update()

    def paintEvent(self, event):
        p = painter(self)
        if self.underMouse() or self.hasFocus() or self.active:
            rounded(p, QRectF(self.rect()).adjusted(1, 1, -1, -1), 6, "#F1F6FF")
        draw_icon(p, "date", 22, 19, 20, BLUE)
        label(p, QRectF(42, -1, 95, 38), self.text(), font(17, True, True))
        label(p, QRectF(138, 0, 38, 38), "周" + WEEK[self.day.weekday()], font(14), MUTED)
        draw_icon(p, "down", 189, 19, 16, MUTED)


def divider(height):
    line = QFrame()
    line.setFixedSize(1, height)
    line.setStyleSheet("background:#DBE2ED")
    return line


def plot_curve(p, area, data, low, high, color, mini=False):
    path = QPainterPath()
    for i, (hour, value) in enumerate(zip(HOURS, data)):
        x = area.left() + area.width() * hour / (HOURS[-1] if mini else 24)
        y = area.bottom() - (value - low) / (high - low) * area.height()
        if i == 0:
            path.moveTo(x, y)
        else:
            path.lineTo(x, y)
    end = path.currentPosition()
    fill = QPainterPath(path)
    fill.lineTo(end.x(), area.bottom())
    fill.lineTo(area.left(), area.bottom())
    fill.closeSubpath()
    gradient = QLinearGradient(area.topLeft(), area.bottomLeft())
    gradient.setColorAt(0, tint(color, 48 if mini else 31))
    gradient.setColorAt(1, tint(color, 2))
    p.fillPath(fill, gradient)
    p.setPen(stroke(color, 1.6 if mini else 2.6))
    p.setBrush(NO_FILL)
    p.drawPath(path)
    if not mini:
        p.setPen(stroke("white", 2))
        p.setBrush(QColor(color))
        p.drawEllipse(end, 5, 5)


class ChannelCard(Button):
    def __init__(self, channel):
        super().__init__(CHANNELS[channel])
        self.index = channel
        self.setCheckable(True)
        self.setChecked(channel < 2)
        self.setMinimumSize(125, 114)
        self.setMaximumSize(16777215, 158)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        shadow(self, 8, 2, 11)

    def set_data(self, values):
        self.data = values
        self.setAccessibleDescription(f"最新温度 {values[-1]:.1f} 摄氏度")
        self.update()

    def paintEvent(self, event):
        p = painter(self)
        w, h = self.width(), self.height()
        inset = 17 if w > 156 else 13
        active = self.isChecked()
        hot = self.underMouse() or self.hasFocus()
        color = COLORS[self.index]
        box = QRectF(1, 1, w-2, h-2)
        rounded(p, box, 13, "#FFFFFF", EDGE)
        if active or hot:
            rounded(p, box, 13, tint(color, 17 if hot else 10), color, 2 if hot else 1.5)
        label(p, QRectF(inset, 12, w-2*inset, 24), self.text(), font(16 if w>150 else 15, True))
        cx = w-inset-9
        rounded(p, QRectF(cx-8.5, 15.5, 17, 17), 4, color if active else "#FFFFFF",
                color if active or hot else "#BAC6D6", 1.5)
        if active:
            draw_icon(p, "check", cx, 24, 18, "white")
        face = font(31 if h>126 else 28, True, True)
        value = f"{self.data[-1]:.1f}"
        text_color = VALUE_COLORS[self.index] if active else "#43536B"
        cy = h*.44
        label(p, QRectF(inset-1, cy-23, w-inset, 44), value, face, text_color)
        unit_x = inset + p.fontMetrics().horizontalAdvance(value) + 5
        label(p, QRectF(unit_x, cy-10, 34, 28), "°C", font(17, False, True), text_color)
        area = QRectF(inset, h*.66, w-inset*2, h*.34-13)
        plot_curve(p, area, self.data, 40, 92, color if active else "#A3B2C8", True)


class Trend(QWidget):
    pointer = None

    def __init__(self):
        super().__init__()
        self.setMouseTracking(True)
        self.setMinimumHeight(300)
        self.setAccessibleName("温度趋势")
        shadow(self)

    def set_series(self, data):
        self.data = data
        self.pointer = None
        self.update()

    def plot_area(self):
        return QRectF(74, 84, self.width()-116, self.height()-139)

    def mouseMoveEvent(self, event):
        pos = event.position()
        self.pointer = pos if self.plot_area().contains(pos) and self.data else None
        self.setCursor(Qt.CursorShape.CrossCursor if self.pointer else Qt.CursorShape.ArrowCursor)
        self.update()

    def leaveEvent(self, event):
        self.pointer = None
        self.update()

    def paintEvent(self, event):
        p = painter(self)
        w, h = self.width(), self.height()
        rounded(p, QRectF(.5, .5, w-1, h-1), 15, "#FFFFFF", EDGE)
        label(p, QRectF(25, 15, 112, 34), "温度趋势", font(19, True))
        compact = len(self.data) >= 5 and w < 1050
        if not compact:
            draw_icon(p, "clock", w-145, 33, 18, MUTED)
            label(p, QRectF(w-128, 17, 124, 32), "采样间隔  5 分钟", font(14), MUTED)
        if not self.data:
            label(p, QRectF(self.rect()), "请勾选下方通道以查看温度趋势", font(16), MUTED, CENTER)
            return
        p.fillRect(122, 24, 1, 18, QColor(EDGE))
        x = 144
        for i in self.data:
            color = COLORS[i]
            p.setPen(stroke(color, 2.4))
            p.drawLine(x, 33, x+23, 33)
            p.setBrush(QColor("white"))
            p.drawEllipse(QPointF(x+11.5, 33), 3.8, 3.8)
            label(p, QRectF(x+31, 18, 80, 30), CHANNELS[i], font(14), "#40506A")
            x += p.fontMetrics().horizontalAdvance(CHANNELS[i]) + 51

        area = self.plot_area()
        lo = min(min(line) for line in self.data.values())
        hi = max(max(line) for line in self.data.values())
        step = 10 if hi-lo > 34 else 5
        low = int((lo-1)//step)*step
        high = -int(-(hi+1)//step)*step
        axis = font(14, False, True)
        grid = QPen(QColor("#DCE4EF"), 1)
        grid.setDashPattern([4, 4])
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        for tick in range(low, high+1, step):
            y = round(area.bottom() - (tick-low)/(high-low)*area.height())
            label(p, QRectF(8, y-13, 50, 26), f"{tick}°C", axis, MUTED, ALIGN.AlignRight | ALIGN.AlignVCenter)
            p.setPen(grid if tick != low else QPen(QColor("#D7E0EC")))
            p.drawLine(int(area.left()), y, int(area.right()), y)
        for hour in range(0, 25, 2 if w >= 840 else 3):
            x = round(area.left() + area.width() * hour/24)
            label(p, QRectF(x-34, area.bottom()+9, 68, 28), f"{hour:02d}:00", axis, MUTED, CENTER)
            p.setPen(QColor("#EFF3F8"))
            p.drawLine(x, round(area.top())+1, x, round(area.bottom())-1)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for i, values in self.data.items():
            plot_curve(p, area, values, low, high, COLORS[i])
        if self.pointer:
            self.draw_values(p, area, low, high)

    def draw_values(self, p, area, low, high):
        index = min(len(HOURS)-1, max(0, round((self.pointer.x()-area.left())/area.width()*len(HOURS))))
        x = area.left() + area.width()*HOURS[index]/24
        p.setPen(QPen(QColor("#8B9FB8"), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(x, area.top()), QPointF(x, area.bottom()))
        width, height = 192, 48 + len(self.data)*26
        left = x+16 if x+width+16 < area.right() else x-16-width
        top = max(area.top(), min(area.bottom()-height, self.pointer.y()-height/2))
        rounded(p, QRectF(left, top, width, height), 10, tint("#172740", 241))
        label(p, QRectF(left+14, top+8, 82, 24), f"{index//12:02d}:{index%12*5:02d}", font(16, True, True), "white")
        for row, (i, data) in enumerate(self.data.items()):
            y = area.bottom()-(data[index]-low)/(high-low)*area.height()
            p.setPen(stroke("#FFFFFF", 2))
            p.setBrush(QColor(COLORS[i]))
            p.drawEllipse(QPointF(x, y), 5, 5)
            ty = top+49+row*26
            p.setPen(NO_PEN)
            p.drawEllipse(QPointF(left+18, ty), 4, 4)
            label(p, QRectF(left+31, ty-12, 80, 24), CHANNELS[i], font(14), "white")
            label(p, QRectF(left+104, ty-12, 73, 24), f"{data[index]:.1f} °C", font(15, True, True), "white", ALIGN.AlignRight | ALIGN.AlignVCenter)


class DayButton(Button):
    day = None
    selected = False
    outside = False

    def __init__(self):
        super().__init__("")
        self.setFixedSize(42, 39)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def paintEvent(self, event):
        if not self.day:
            return
        p = painter(self)
        box = QRectF(4, 2.5, 34, 34)
        color = "#A5B1C2" if self.outside else INK
        if self.selected:
            rounded(p, box, 17, BLUE)
            color = "white"
        elif self.underMouse():
            rounded(p, box, 17, "#EAF2FF")
            color = BLUE
        elif self.day == date.today():
            rounded(p, box, 17, "white", BLUE)
            color = BLUE
        label(p, QRectF(self.rect()), str(self.day.day), font(16, self.selected, True), color, CENTER)


class CalendarPanel(QWidget):
    def __init__(self, window):
        super().__init__(window)
        self.host = window
        self.setFixedSize(332, 396)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("选择日期")
        self.setCursor(Qt.CursorShape.ArrowCursor)
        shadow(self, 32, 7, 54)
        self.buttons = []
        for x, name, icon, step in [
            (10, "上一年", "double-left", -12), (46, "上个月", "left", -1),
            (252, "下个月", "right", 1), (288, "下一年", "double-right", 12)
        ]:
            button = Button(name, icon)
            button.setParent(self)
            button.setGeometry(x, 11, 34, 34)
            button.clicked.connect(lambda _, n=step: self.change_month(n))
            self.buttons.append((button, step))
        self.days = []
        for i in range(42):
            b = DayButton()
            b.setParent(self)
            b.move(19+i%7*42, 95+i//7*39)
            b.clicked.connect(lambda _, cell=b: self.host.set_date(cell.day))
            self.days.append(b)
        self.today = Button("今天")
        self.today.setParent(self)
        self.today.move(260, 350)
        self.today.clicked.connect(lambda: window.set_date(date.today()))
        self.hide()

    def change_month(self, n):
        moved = QDate(self.cursor_day.year, self.cursor_day.month, self.cursor_day.day).addMonths(n)
        if 1 <= moved.year() <= 9999:
            self.show_month(moved.toPyDate())

    def show_month(self, day):
        self.cursor_day = day
        first = day.replace(day=1)
        start = first.toordinal()-first.weekday()
        for i, cell in enumerate(self.days):
            inside = 1 <= start+i <= date.max.toordinal()
            cell.day = date.fromordinal(start+i) if inside else None
            cell.setEnabled(inside)
            cell.setText(str(cell.day.day) if inside else "")
            cell.setAccessibleName(cell.day.isoformat() if inside else "")
            cell.selected = cell.day == self.host.day
            cell.outside = inside and cell.day.month != day.month
            cell.update()
        for button, step in self.buttons:
            button.setEnabled(0 < (day.year-1)*12 + day.month + step <= 9999*12)
        self.update()

    def paintEvent(self, event):
        p = painter(self)
        rounded(p, QRectF(self.rect()).adjusted(.5, .5, -.5, -.5), 14, "#FFFFFF", EDGE)
        day = self.cursor_day
        label(p, QRectF(84, 11, 164, 34), f"{day.year}年 {day.month}月", font(16, True), INK, CENTER)
        for n, name in enumerate(WEEK):
            label(p, QRectF(19+n*42, 58, 42, 34), name, font(14), MUTED, CENTER)
        for y in (55, 338):
            p.fillRect(1, y, self.width()-2, 1, QColor(EDGE))
        label(p, QRectF(20, 350, 204, 34), "已选  " + self.host.day.isoformat(), font(14), MUTED)

    def keyPressEvent(self, event):
        key = event.key()
        if key in (KEY.Key_Return, KEY.Key_Enter, KEY.Key_Space):
            self.host.set_date(self.cursor_day)
        elif key in (KEY.Key_PageUp, KEY.Key_PageDown):
            self.change_month(-1 if key == KEY.Key_PageUp else 1)
        else:
            offsets = {KEY.Key_Left: -1, KEY.Key_Right: 1, KEY.Key_Up: -7, KEY.Key_Down: 7}
            if key not in offsets:
                super().keyPressEvent(event)
                return
            ordinal = self.cursor_day.toordinal() + offsets[key]
            if 1 <= ordinal <= date.max.toordinal():
                self.show_month(date.fromordinal(ordinal))
        for cell in self.days:
            cell.selected = cell.day == self.cursor_day


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("设备温度监测")
        self.setWindowIcon(QIcon(logo(128)))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFocus()
        self.setMinimumSize(900, 620)
        self.resize(1180, 760)
        self.setObjectName("window")
        self.setStyleSheet("#window {background:#F3F6FB;}")
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = QWidget()
        header.setObjectName("header")
        header.setStyleSheet("#header {background:white; border-bottom:1px solid #DFE6EF;}")
        header.setFixedHeight(80)
        bar = QHBoxLayout(header)
        bar.setContentsMargins(28, 0, 28, 0)
        bar.setSpacing(13)
        app_icon = QLabel()
        img = logo(120)
        img.setDevicePixelRatio(3)
        app_icon.setPixmap(img)
        bar.addWidget(app_icon)
        bar.addWidget(text_widget("设备温度监测", 23, True))
        bar.addStretch()
        self.picker = QFrame()
        self.picker.setObjectName("picker")
        self.picker.setFixedHeight(42)
        dates = QHBoxLayout(self.picker)
        dates.setContentsMargins(1, 1, 1, 1)
        dates.setSpacing(0)
        self.previous = Button("前一天", "left")
        self.next_day = Button("后一天", "right")
        self.previous.clicked.connect(lambda: self.set_date(self.day-timedelta(days=1)))
        self.next_day.clicked.connect(lambda: self.set_date(self.day+timedelta(days=1)))
        self.date_button = DateButton()
        self.date_button.clicked.connect(self.toggle_calendar)
        for widget in (self.previous, divider(20), self.date_button, divider(20), self.next_day):
            dates.addWidget(widget)
        bar.addWidget(self.picker)
        root.addWidget(header)

        body = QVBoxLayout()
        body.setContentsMargins(28, 24, 28, 26)
        body.setSpacing(0)
        root.addLayout(body, 1)
        self.chart = Trend()
        body.addWidget(self.chart, 3)
        sub = QHBoxLayout()
        sub.setContentsMargins(1, 19, 0, 11)
        sub.setSpacing(12)
        sub.addWidget(text_widget("监测通道", 19, True))
        self.count = text_widget("", 14, False, BLUE)
        self.count.setStyleSheet("background:#E4EDFE; color:#2C61CA; padding:3px 10px; border-radius:7px")
        sub.addWidget(self.count, 0, CENTER)
        sub.addSpacing(1)
        sub.addWidget(divider(16))
        sub.addWidget(text_widget("最新温度  23:55", 14, False, MUTED))
        sub.addStretch(1)
        self.select_all = Button("全选")
        self.clear_all = Button("清空")
        self.select_all.clicked.connect(lambda: self.select_channels(True))
        self.clear_all.clicked.connect(lambda: self.select_channels(False))
        sub.addWidget(self.select_all)
        sub.addWidget(divider(15))
        sub.addWidget(self.clear_all)
        body.addLayout(sub)
        tiles = QHBoxLayout()
        tiles.setSpacing(14)
        self.cards = []
        for i in range(len(CHANNELS)):
            card = ChannelCard(i)
            card.toggled.connect(self.sync_chart)
            tiles.addWidget(card, 1)
            self.cards.append(card)
        body.addLayout(tiles, 1)
        self.calendar = CalendarPanel(self)
        self.set_date(DEFAULT_DATE)
        self.escape = QShortcut(QKeySequence("Esc"), self)
        self.escape.activated.connect(self.close_calendar)

    def select_channels(self, checked):
        for card in self.cards:
            card.blockSignals(True)
            card.setChecked(checked)
            card.blockSignals(False)
        self.sync_chart()

    def sync_chart(self):
        selected = {c.index: c.data for c in self.cards if c.isChecked()}
        self.count.setText(f"已选 {len(selected)} / {len(CHANNELS)}")
        self.clear_all.setEnabled(bool(selected))
        self.select_all.setEnabled(len(selected) < len(CHANNELS))
        self.chart.set_series(selected)

    def set_date(self, day):
        self.close_calendar()
        self.day = day
        self.previous.setEnabled(day > date.min)
        self.next_day.setEnabled(day < date.max)
        self.date_button.set_day(day)
        for card in self.cards:
            card.set_data(series(day, card.text()))
        self.sync_chart()

    def toggle_calendar(self):
        if self.calendar.isVisible():
            self.close_calendar()
        else:
            self.open_calendar()

    def calendar_style(self, active):
        self.date_button.active = active
        edge = BLUE if active else "#D2DCEA"
        self.picker.setStyleSheet(f"#picker {{background:white;border:1px solid {edge};border-radius:10px;}}")
        self.date_button.update()

    def open_calendar(self):
        self.calendar_style(True)
        self.calendar.show_month(self.day)
        self.calendar.move(self.width()-28-self.calendar.width(), 69)
        self.calendar.raise_()
        self.calendar.show()
        self.calendar.setFocus()
        QApplication.instance().installEventFilter(self)

    def close_calendar(self):
        if not self.calendar.isHidden():
            QApplication.instance().removeEventFilter(self)
            self.calendar.hide()
            self.date_button.setFocus()
        self.calendar_style(False)

    def eventFilter(self, target, event):
        if event.type() == QEvent.Type.MouseButtonPress:
            point = event.globalPosition().toPoint()
            if (not self.calendar.rect().contains(self.calendar.mapFromGlobal(point))
                    and not self.date_button.rect().contains(self.date_button.mapFromGlobal(point))):
                self.close_calendar()
        elif target is self and event.type() in (QEvent.Type.WindowDeactivate, QEvent.Type.Hide):
            self.close_calendar()
        return super().eventFilter(target, event)

    def resizeEvent(self, event):
        if self.calendar.isVisible():
            self.calendar.move(self.width()-28-self.calendar.width(), 69)
        super().resizeEvent(event)


def create_window():
    return MainWindow()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = create_window()
    window.show()
    sys.exit(app.exec())


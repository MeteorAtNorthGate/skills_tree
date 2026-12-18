"""每日设备温度对比，运行 python main.py 启动。"""

import calendar
import math
import sys
from datetime import date, timedelta

from PyQt6.QtCore import QPoint, QPointF, QRect, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import (
    QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPen,
    QPixmap, QRadialGradient,
)
from PyQt6.QtWidgets import QApplication, QCheckBox, QPushButton, QWidget

from fixture import CHANNELS, DEFAULT_DATE, HOURS, series


INK, MUTED, PLUM, ACCENT = "#28284E", "#5A527B", "#763F5A", "#B03E5F"
COLORS = ("#526FA2", "#A85B82", "#228374", "#BA6730", "#7957B3", "#337E9B")
WEEK = "一二三四五六日"
NO_PEN, NO_BRUSH = Qt.PenStyle.NoPen, Qt.BrushStyle.NoBrush
CENTER = Qt.AlignmentFlag.AlignCenter
LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
K = Qt.Key


def tint(color, opacity):
    c = QColor(color)
    c.setAlphaF(opacity)
    return c


def face(px, bold=False, numbers=False):
    f = QFont("Segoe UI" if numbers else "Microsoft YaHei UI")
    f.setPixelSize(px)
    if bold:
        f.setWeight(QFont.Weight.DemiBold if numbers else QFont.Weight.Bold)
    return f


def pen(c, width=1):
    return QPen(QColor(c), width, Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


def surface(p, rect, radius, fill, border=None):
    p.setPen(pen(border) if border else NO_PEN)
    p.setBrush(fill)
    p.drawRoundedRect(QRectF(rect), radius, radius)


def glass(p, rect, opacity, radius=16, shadow=0.1):
    r = QRectF(rect)
    # Keep the shadow out of the glass so the background can show through.
    mask = QPainterPath()
    mask.addRect(r.adjusted(-18, -18, 18, 24))
    mask.addRoundedRect(r, radius, radius)
    p.save()
    p.setClipPath(mask)
    for i in range(1, 12):
        d = i * 1.25
        surface(p, r.translated(0, 5).adjusted(-d, -d, d, d),
                radius + d, tint(INK, shadow * (12 - i) / 66))
    p.restore()
    surface(p, r, radius, tint("white", opacity), tint("white", .88))


def label(p, rect, s, font, color=INK, align=LEFT):
    p.setPen(QColor(color))
    p.setFont(font)
    p.drawText(QRectF(rect), align, s)


def stroke(p, *points):
    path = QPainterPath(QPointF(*points[0]))
    for pt in points[1:]:
        path.lineTo(*pt)
    p.drawPath(path)


def symbol(p, name, x, y, size, color=PLUM):
    """Icons share a 24-unit grid."""
    p.save()
    p.translate(x - size / 2, y - size / 2)
    p.scale(size / 24, size / 24)
    p.setBrush(NO_BRUSH)
    p.setPen(pen(color, 1.8))
    if name == "thermo":
        p.setPen(pen(PLUM, 1.65))
        path = QPainterPath(QPointF(6, 12.6))
        path.lineTo(6, 5)
        path.arcTo(6, 2, 6, 6, 180, -180)
        path.lineTo(12, 12.6)
        path.arcTo(3.8, 11.6, 10.4, 10.4, 55, -290)
        p.drawPath(path)
        for v, w in [(4, 4), (8, 2.5), (12, 4)]:
            stroke(p, (15.5, v), (15.5 + w, v))
        p.setPen(pen(ACCENT, 1.75))
        stroke(p, (9, 9), (9, 17))
        p.setBrush(QColor(ACCENT))
        p.drawEllipse(QPointF(9, 16.8), 1.6, 1.6)
    elif name == "calendar":
        p.drawRoundedRect(QRectF(2.8, 4.8, 18.4, 16.4), 3, 3)
        for u in (7.5, 16.5):
            stroke(p, (u, 2.5), (u, 7))
        stroke(p, (3.5, 10), (20.5, 10))
        for u in (8, 12, 16):
            p.drawPoint(QPointF(u, 15))
    elif name == "clock":
        p.drawEllipse(QPointF(12, 12), 9, 9)
        stroke(p, (12, 6.6), (12, 12), (15.8, 14))
    elif name == "down":
        stroke(p, (6, 9), (12, 15), (18, 9))
    else:
        if name.startswith("next"):
            p.translate(24, 0)
            p.scale(-1, 1)
        for u in ([12, 18] if name.endswith("year") else [15]):
            stroke(p, (u, 6), (u - 6, 12), (u, 18))
    p.restore()


def day_text(d):
    return f"{d.year}年{d.month}月{d.day}日"


def time_text(sample):
    h, m = divmod(round(HOURS[sample] * 60), 60)
    return f"{h:02}:{m:02}"


class Control(QPushButton):
    def __init__(self, parent, name, title, callback):
        super().__init__(title, parent)
        self.name = name
        self.setAccessibleName(title)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAutoDefault(False)
        self.clicked.connect(callback)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        x, y = self.width() / 2, self.height() / 2
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        active = self.isDown() or (self.name == "date" and self.parent().popup.isVisible())
        if active or self.underMouse() and self.isEnabled():
            surface(p, r, 8, tint(ACCENT, .11 if active else .06))
        if self.hasFocus() and self.window().isActiveWindow():
            surface(p, r, 8, NO_BRUSH, tint(PLUM, .7))
        color = PLUM if self.isEnabled() else "#B9B5C1"
        if self.name == "date":
            d = self.parent().day
            symbol(p, "calendar", 21, y, 20, color)
            label(p, r.adjusted(35, 0, -69, 0), day_text(d), face(15, True), INK, CENTER)
            label(p, QRectF(self.width()-66, 0, 34, 2*y), "周"+WEEK[d.weekday()],
                  face(14), MUTED, CENTER)
            symbol(p, "down", self.width()-18, y, 16, color)
        elif self.name == "action":
            label(p, r, self.text(), face(14, True), color, CENTER)
        else:
            symbol(p, self.name, x, y, 19, color)

    def keyPressEvent(self, event):
        if event.key() in (K.Key_Return, K.Key_Enter):
            self.click()
        else:
            super().keyPressEvent(event)


class Calendar(QWidget):
    chosen = pyqtSignal(object)

    def __init__(self, parent):
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setAccessibleName("选择日期")
        self.setFixedSize(362, 414)
        self.hover = self.pressed = None
        self.keyboard = False
        self.nav = []
        for x, icon, desc, delta in [
            (28, "prevyear", "上一年", -12), (66, "prev", "上个月", -1),
            (262, "next", "下个月", 1), (300, "nextyear", "下一年", 12),
        ]:
            b = Control(self, icon, desc, lambda _, n=delta: self.shift(n))
            b.setGeometry(x, 26, 34, 34)
            self.nav.append((b, delta))
        self.today = Control(self, "action", "今天", lambda: self.pick(date.today()))
        self.today.setGeometry(151, 353, 60, 34)

    def present(self, anchor, current):
        self.selected = current
        self.keyboard = False
        self.pressed = None
        self.set_page(current)
        pos = anchor.mapToGlobal(QPoint(anchor.width() - self.width() + 15, anchor.height() - 7))
        bounds = anchor.screen().availableGeometry()
        if pos.y() + self.height() > bounds.bottom() and pos.y() - anchor.height() - self.height() > bounds.top():
            pos.setY(pos.y() - anchor.height() - self.height() + 14)
        if bounds.contains(anchor.mapToGlobal(anchor.rect().center())):
            pos.setX(max(bounds.left(), min(pos.x(), bounds.right() - self.width() + 1)))
        self.move(pos)
        self.show()
        self.setFocus()

    def set_page(self, day):
        self.cursor_day = day
        self.hover = None
        first = day.replace(day=1)
        start = first.toordinal() - first.weekday()
        self.cells = [date.fromordinal(n) if 1 <= n <= date.max.toordinal() else None
                      for n in range(start, start+42)]
        for b, delta in self.nav:
            b.setEnabled(0 <= (day.year-1)*12 + day.month-1 + delta < 9999*12)
        self.update()

    def shift(self, delta):
        d = self.cursor_day
        y, m = divmod(d.year * 12 + d.month - 1 + delta, 12)
        if 1 <= y <= 9999:
            self.set_page(date(y, m+1, min(d.day, calendar.monthrange(y, m+1)[1])))

    def pick(self, day):
        self.hide()
        self.chosen.emit(day)

    def hideEvent(self, event):
        self.parent().date_button.setFocus()
        self.parent().date_button.update()

    def day_at(self, pos):
        col, row = (pos.x()-27)//44, (pos.y()-97)//41
        if 0 <= col < 7 and 0 <= row < 6:
            return self.cells[row * 7 + col]

    def mouseMoveEvent(self, event):
        self.hover = self.day_at(event.pos())
        self.setCursor(Qt.CursorShape.PointingHandCursor if self.hover else Qt.CursorShape.ArrowCursor)
        self.update()

    def leaveEvent(self, event):
        self.hover = None
        self.update()

    def mousePressEvent(self, event):
        if not self.rect().adjusted(14, 14, -14, -14).contains(event.pos()):
            self.setAttribute(Qt.WidgetAttribute.WA_NoMouseReplay)
            self.hide()
        elif event.button() == Qt.MouseButton.LeftButton:
            self.pressed = self.day_at(event.pos())

    def mouseReleaseEvent(self, event):
        if self.pressed and self.pressed == self.day_at(event.pos()):
            self.pick(self.pressed)
        self.pressed = None

    def keyPressEvent(self, event):
        key = event.key()
        steps = {K.Key_Up:-7, K.Key_Down:7, K.Key_Left:-1, K.Key_Right:1}
        self.keyboard = True
        if key == K.Key_Escape:
            self.hide()
        elif key in (K.Key_Return, K.Key_Enter, K.Key_Space):
            self.pick(self.cursor_day)
        elif key in (K.Key_PageUp, K.Key_PageDown):
            n = 12 if event.modifiers() & Qt.KeyboardModifier.ControlModifier else 1
            self.shift(n if key == K.Key_PageDown else -n)
        elif key in steps:
            n = self.cursor_day.toordinal() + steps[key]
            if 1 <= n <= date.max.toordinal():
                self.set_page(date.fromordinal(n))
        elif key == K.Key_Home:
            self.set_page(date.today())
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        glass(p, QRectF(15, 14, 332, 382), .99, 16, .2)
        d = self.cursor_day
        label(p, QRectF(100, 21, 162, 43), f"{d.year}年{d.month}月", face(17, True), INK, CENTER)
        for i, s in enumerate(WEEK):
            label(p, QRectF(27+44*i, 63, 44, 33), s, face(13),
                  MUTED if i < 5 else PLUM, CENTER)
        today = date.today()
        for i, day in enumerate(self.cells):
            if not day:
                continue
            r = QRectF(31+44*(i%7), 99+41*(i//7), 36, 36)
            selected = day == self.selected
            color = INK if day.month == d.month else "#9893A7"
            if selected:
                surface(p, r, 10, QColor(ACCENT))
                color = "white"
            elif self.hover == day:
                surface(p, r, 10, tint(ACCENT, .1))
            if day == today and not selected:
                surface(p, r, 10, NO_BRUSH, tint(ACCENT, .62))
                color = ACCENT
            if self.keyboard and self.cursor_day == day:
                surface(p, r.adjusted(-1,-1,1,1), 11, NO_BRUSH, PLUM)
            label(p, r, str(day.day), face(15, selected, True), color, CENTER)
        p.setPen(pen(tint(INK, .1)))
        p.drawLine(34, 347, 328, 347)


class Channel(QCheckBox):
    def __init__(self, parent, index):
        super().__init__(CHANNELS[index], parent)
        self.color = COLORS[index]
        self.setChecked(index < 2)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggled.connect(parent.refresh)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        on, c = self.isChecked(), self.color
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        alpha = .13 if self.isDown() else .09 if self.underMouse() else .06 if on else 0
        surface(p, r, 10, tint(c, alpha), tint(c, .3) if on else None)
        if self.hasFocus() and self.window().isActiveWindow():
            surface(p, r.adjusted(-1,-1,1,1), 11, NO_BRUSH, c)
        x, y = max(11, self.width()//10), self.height()*.295
        surface(p, QRectF(x, y-8.5, 17, 17), 4, QColor(c if on else "white"),
                c if on or self.underMouse() else "#ABA9BD")
        if on:
            p.setPen(pen("white", 2))
            stroke(p, (x+4, y), (x+7, y+3.1), (x+13, y-3.3))
        label(p, QRectF(x+26, y-14, 85, 28), self.text(), face(15, on), INK if on else MUTED)
        size = min(30, self.height()//3, self.width()//5)
        number = f"{self.value:.1f}"
        font = face(size, True, True)
        baseline = round(self.height()*.7 + size*.34)
        p.setFont(font)
        p.setPen(QColor(c if on else MUTED))
        p.drawText(x, baseline, number)
        unit_x = x + p.fontMetrics().horizontalAdvance(number) + 6
        p.setFont(face(16, False, True))
        p.drawText(unit_x, baseline-1, "°C")


class Chart(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("温度曲线，按左右方向键查看采样值")
        self.sample = None
        self.lines = {}

    def set_data(self, lines):
        self.lines = lines
        self.sample = None
        if lines:
            lo = min(map(min, lines.values()))
            hi = max(map(max, lines.values()))
            self.step = 5 if hi-lo < 36 else 10
            self.minimum = self.step*math.floor((lo-1)/self.step)
            self.maximum = self.step*math.ceil((hi+1)/self.step)
        self.update()

    def plot(self):
        return QRectF(self.rect()).adjusted(58, 62, -33, -47)

    def mouseMoveEvent(self, event):
        pos, rect = event.position(), self.plot()
        if self.lines and rect.contains(pos):
            self.sample = min(len(HOURS)-1, round((pos.x()-rect.left())/rect.width()*len(HOURS)))
            self.setCursor(Qt.CursorShape.CrossCursor)
        else:
            self.sample = None
            self.unsetCursor()
        self.update()

    def leaveEvent(self, event):
        self.sample = None
        self.update()

    def focusOutEvent(self, event):
        self.sample = None
        super().focusOutEvent(event)
        self.update()

    def keyPressEvent(self, event):
        k = event.key()
        if not self.lines:
            return super().keyPressEvent(event)
        if k in (K.Key_Left, K.Key_Right):
            i = self.sample if self.sample is not None else (-1 if k == K.Key_Right else len(HOURS))
            self.sample = max(0, min(len(HOURS)-1, i + (1 if k == K.Key_Right else -1)))
        elif k in (K.Key_Home, K.Key_End):
            self.sample = 0 if k == K.Key_Home else len(HOURS)-1
        elif k == K.Key_Escape:
            self.sample = None
        else:
            return super().keyPressEvent(event)
        self.update()

    @staticmethod
    def marker(p, i, x, y, radius):
        p.save()
        p.translate(x, y)
        p.setPen(pen(COLORS[i], 2.3))
        p.setBrush(QColor("white"))
        if i % 2:
            p.rotate(45)
            p.drawRoundedRect(QRectF(-radius, -radius, 2*radius, 2*radius), 1, 1)
        else:
            p.drawEllipse(QPointF(), radius, radius)
        p.restore()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.plot()
        if self.hasFocus() and self.window().isActiveWindow():
            surface(p, self.rect().adjusted(2,2,-2,-2), 9, NO_BRUSH, tint(PLUM, .42))
        if not self.lines:
            label(p, self.rect(), "勾选下方通道查看温度曲线", face(16), MUTED, CENTER)
            return
        label(p, QRectF(18, 5, 94, 40), "温度 (°C)", face(14, True), MUTED)
        spacing = min(123, (self.width()-127)//len(self.lines))
        for n, i in enumerate(reversed(self.lines)):
            x = self.width()-115-spacing*n
            p.setPen(pen(COLORS[i], 2.5))
            p.drawLine(x, 26, x+23, 26)
            self.marker(p, i, x+11.5, 26, 3.4)
            label(p, QRectF(x+31, 5, 80, 40), CHANNELS[i], face(14), INK)

        def px(hour):
            return rect.left() + hour*rect.width()/24

        def py(v):
            return rect.bottom() - (v-self.minimum)*rect.height()/(self.maximum-self.minimum)

        ticks = face(14, False, True)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        for hour in range(0, 25, 2 if rect.width() >= 810 else 3):
            x = px(hour)
            p.setPen(pen(tint(INK, .05)))
            p.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
            label(p, QRectF(x-29, rect.bottom()+7, 58, 26), f"{hour:02}:00", ticks, MUTED, CENTER)
        for v in range(self.minimum, self.maximum+1, self.step):
            y = py(v)
            grid = pen(tint(INK, .15 if v == self.minimum else .12))
            if v != self.minimum:
                grid.setDashPattern([4, 4])
            p.setPen(grid)
            p.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
            label(p, QRectF(0, y-13, rect.left()-14, 26), str(v), ticks, MUTED, RIGHT)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        # Paint the translucent areas first, keeping the strokes at full contrast.
        paths = {}
        for i, values in self.lines.items():
            path = QPainterPath(QPointF(px(0), py(values[0])))
            for t, v in zip(HOURS[1:], values[1:]):
                path.lineTo(px(t), py(v))
            paths[i] = path
            if len(self.lines) <= 2:
                area = QPainterPath(path)
                area.lineTo(px(HOURS[-1]), rect.bottom())
                area.lineTo(rect.bottomLeft())
                wash = QLinearGradient(rect.topLeft(), rect.bottomLeft())
                wash.setColorAt(0, tint(COLORS[i], .10))
                wash.setColorAt(1, tint(COLORS[i], 0))
                p.fillPath(area, wash)
        for i, path in paths.items():
            p.strokePath(path, pen(COLORS[i], 2.5 if len(paths) <= 3 else 2.1))
        j = self.sample if self.sample is not None else -1
        x = px(HOURS[j])
        if self.sample is not None:
            p.setPen(pen(tint(INK, .45)))
            p.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
        for i, values in self.lines.items():
            self.marker(p, i, x, py(values[j]), 4)
        if self.sample is not None:
            self.detail(p, x, j, rect)

    def detail(self, p, x, j, rect):
        x += 16 if x+218 < rect.right() else -208
        y = min(rect.top()+8, self.height()-66-27*len(self.lines))
        glass(p, QRectF(x, y, 192, 48+27*len(self.lines)), .99, 10, .18)
        label(p, QRectF(x+14, y+6, 90, 28), time_text(j), face(15, True, True))
        for i, values in self.lines.items():
            y += 27
            surface(p, QRectF(x+15, y+20, 8, 8), 4, QColor(COLORS[i]))
            label(p, QRectF(x+31, y+10, 80, 28), CHANNELS[i], face(14))
            label(p, QRectF(x+101, y+10, 76, 28), f"{values[j]:.1f} °C",
                  face(15, True, True), INK, RIGHT)


class TemperatureWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("设备温度")
        icon = QPixmap(64, 64)
        icon.fill(Qt.GlobalColor.transparent)
        p = QPainter(icon)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        symbol(p, "thermo", 32, 32, 64)
        p.end()
        self.setWindowIcon(QIcon(icon))
        self.setMinimumSize(868, 555)
        self.resize(1180, 760)
        self.prev = Control(self, "prev", "前一天", lambda: self.load(self.day-timedelta(days=1)))
        self.date_button = Control(self, "date", "选择日期", self.open_calendar)
        self.next = Control(self, "next", "后一天", lambda: self.load(self.day+timedelta(days=1)))
        self.chart = Chart(self)
        self.toggle = Control(self, "action", "全选", self.toggle_all)
        self.channels = [Channel(self, i) for i in range(len(CHANNELS))]
        self.popup = Calendar(self)
        self.popup.chosen.connect(self.load)
        self.load(DEFAULT_DATE)
        self.setFocus()

    def open_calendar(self):
        self.popup.present(self.next, self.day)
        self.date_button.update()

    def load(self, day):
        self.day = day
        self.prev.setEnabled(day != date.min)
        self.next.setEnabled(day != date.max)
        self.date_button.setAccessibleName("选择日期，"+day_text(day))
        self.date_button.update()
        self.data = [series(day, name) for name in CHANNELS]
        for b, values in zip(self.channels, self.data):
            b.value = values[-1]
            b.setAccessibleDescription(f"最新温度 {b.value:.1f} 摄氏度")
            b.update()
        self.refresh()

    def refresh(self):
        self.chart.set_data({i: self.data[i] for i, b in enumerate(self.channels) if b.isChecked()})
        self.toggle.setText("取消全选" if len(self.chart.lines) == len(CHANNELS) else "全选")
        self.toggle.setAccessibleName(self.toggle.text())
        self.update()

    def toggle_all(self):
        check = len(self.chart.lines) != len(CHANNELS)
        for b in self.channels:
            b.blockSignals(True)
            b.setChecked(check)
            b.blockSignals(False)
        self.refresh()

    def resizeEvent(self, event):
        w, h = self.width(), self.height()
        margin = 24 if w >= 1020 else 18
        header = 78 if h >= 700 else 68
        gap = 18 if h >= 700 else 14
        footer = min(176, max(144, round(h*.231)))
        self.top = QRect(margin, margin, w-margin*2, h-margin*2-gap-footer)
        self.bottom = QRect(margin, h-margin-footer, w-margin*2, footer)
        self.bar = QRect(w-margin-336, margin+(header-40)//2, 312, 40)
        self.prev.setGeometry(self.bar.x(), self.bar.y(), 40, 40)
        self.date_button.setGeometry(self.bar.adjusted(40, 0, -40, 0))
        self.next.setGeometry(self.bar.x()+272, self.bar.y(), 40, 40)
        self.chart.setGeometry(self.top.adjusted(10, header+4, -10, -6))
        row = self.bottom.adjusted(14, 53, -14, -14)
        self.toggle.setGeometry(w-margin-84, self.bottom.y()+10, 74, 34)
        for i, b in enumerate(self.channels):
            left = row.x() + round(row.width()*i/6)
            right = row.x() + round(row.width()*(i+1)/6)
            b.setGeometry(left+3, row.y(), right-left-6, row.height())

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#F2F1F2"))
        for x, y, radius, shade, strength in [
            (.96, .01, .62, "#C9A2B4", .91),
            (.04, .96, .68, "#ACC4D0", .96),
            (.05, .05, .47, "#E0BDCA", .48),
        ]:
            g = QRadialGradient(x*w, y*h, radius*w)
            g.setColorAt(0, tint(shade, strength))
            g.setColorAt(1, tint(shade, 0))
            p.fillRect(self.rect(), g)
        glass(p, self.top, .55)
        glass(p, self.bottom, .83)
        start = self.chart.y()-4
        mask = QPainterPath()
        mask.addRoundedRect(QRectF(self.top), 16, 16)
        p.setClipPath(mask)
        p.fillRect(0, start, w, h-start, tint("white", .83))
        p.setClipping(False)
        p.setPen(pen(tint(INK, .07)))
        p.drawLine(self.top.left(), start, self.top.right(), start)
        x, y = self.top.x()+24, self.bar.y()+20
        symbol(p, "thermo", x+14, y, 35)
        label(p, QRectF(x+42, y-23, 250, 46), "设备温度", face(25, True))
        surface(p, self.bar, 10, tint("white", .73), tint("white", .94))
        p.setPen(pen(tint(PLUM, .16)))
        for i in [40, 272]:
            p.drawLine(self.bar.x()+i, y-9, self.bar.x()+i, y+9)

        y = self.bottom.y()+27
        label(p, QRectF(x, y-17, 95, 34), "最新温度", face(18, True))
        symbol(p, "clock", x+97, y+1, 17, MUTED)
        label(p, QRectF(x+111, y-16, 75, 34), time_text(-1), face(15, False, True), MUTED)
        n = len(self.chart.lines)
        right = self.toggle.x()-9
        label(p, QRectF(right-145, y-17, 129, 34), f"已选 {n} / 6 个通道", face(14), MUTED, RIGHT)
        p.setPen(pen(tint(INK, .18)))
        p.drawLine(right, y-7, right, y+7)
        for a, b in zip(self.channels, self.channels[1:]):
            if not a.isChecked() and not b.isChecked():
                u = b.x()-3
                p.setPen(pen(tint(INK, .11)))
                p.drawLine(u, b.y()+14, u, b.y()+b.height()-14)


def create_window():
    return TemperatureWindow()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = create_window()
    window.show()
    sys.exit(app.exec())

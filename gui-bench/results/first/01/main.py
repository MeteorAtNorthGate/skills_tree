"""Daily temperature viewer. Run with python main.py."""
import calendar
import math
import sys
from datetime import date, timedelta

from PyQt6.QtCore import QEvent, QPoint, QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import (
    QColor, QFont, QIcon, QKeySequence, QLinearGradient, QPainter, QPainterPath,
    QPen, QPixmap, QShortcut,
)
from PyQt6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QFrame, QGraphicsDropShadowEffect,
    QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout,
    QWidget,
)

from fixture import CHANNELS, DEFAULT_DATE, HOURS, series


BLUE = "#3169F6"
INK = "#19253B"
TEXT = "#384761"
SUB = "#687991"
BORDER = "#DFE5EF"
COLORS = (BLUE, "#F58A2B", "#00A18D", "#8959DB", "#E54B72", "#089BC9")
READING_COLORS = ("#245CE1", "#D5630B", "#007F70", "#7440CE", "#CC345C", "#047EA3")
DAYS = "一二三四五六日"
ALIGN = Qt.AlignmentFlag
HAND = Qt.CursorShape.PointingHandCursor
STROKE = Qt.PenStyle.SolidLine
ROUND = Qt.PenCapStyle.RoundCap


def font(px, bold=False, numeric=False):
    f = QFont("Segoe UI" if numeric else "Microsoft YaHei UI")
    f.setPixelSize(px)
    if bold:
        f.setWeight(QFont.Weight.DemiBold if numeric else QFont.Weight.Bold)
    return f


def tint(color, opacity):
    c = QColor(color)
    c.setAlpha(opacity)
    return c


def stroke(color, width=1.6):
    return QPen(QColor(color), width, STROKE, ROUND, Qt.PenJoinStyle.RoundJoin)


def icon(p, name, cx, cy, size, color):
    """Draw the interface symbols in a 24-unit square."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(cx-size/2, cy-size/2)
    p.scale(size/24, size/24)
    p.setPen(stroke(color, 1.85))
    p.setBrush(Qt.BrushStyle.NoBrush)
    if name == "logo":
        grad = QLinearGradient(0, 0, 20, 24)
        grad.setColorAt(0, QColor("#518BFF"))
        grad.setColorAt(1, QColor("#2158E9"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(grad)
        p.drawRoundedRect(QRectF(0, 0, 24, 24), 6.5, 6.5)
        p.setPen(stroke("white", 1.9))
        p.drawPolyline(QPointF(3.8, 12.5), QPointF(7, 12.5), QPointF(10, 5.5),
                       QPointF(14, 18.5), QPointF(16.8, 11.4), QPointF(20.2, 11.4))
    elif name == "calendar":
        p.drawRoundedRect(QRectF(3, 5, 18, 16), 2.6, 2.6)
        p.drawLine(3, 10, 21, 10)
        for x in (8, 16):
            p.drawLine(x, 3, x, 7)
        p.drawLine(8, 15, 11, 15)
    elif name == "clock":
        p.drawEllipse(QPointF(12, 12), 9, 9)
        p.drawPolyline(QPointF(12, 6.7), QPointF(12, 12), QPointF(15.5, 14.1))
    elif name in ("expand", "collapse"):
        p.translate(12, 12)
        for _ in range(4):
            if name == "expand":
                p.drawPolyline(QPointF(3, 9), QPointF(9, 9), QPointF(9, 3))
            else:
                p.drawPolyline(QPointF(3, 9), QPointF(3, 3), QPointF(9, 3))
            p.rotate(90)
    else:
        p.translate(12, 12)
        p.rotate({"prev":180, "next":0, "down":90, "up":270,
                  "prevyear":180, "nextyear":0}[name])
        for x in ((-5.5, 1.5) if name.endswith("year") else (-2,)):
            p.drawPolyline(QPointF(x, -5.5), QPointF(x+5.5, 0), QPointF(x, 5.5))
    p.restore()


def label(text, size, color=INK, bold=False):
    w = QLabel(text)
    w.setFont(font(size, bold))
    w.setStyleSheet(f"color:{color}")
    return w


def surface(w, radius=14):
    w.setObjectName("surface")
    w.setStyleSheet(f"#surface {{background:white; border:1px solid #E2E7EF; border-radius:{radius}px}}")


def shadow(w, blur=14, alpha=15, offset=3):
    effect = QGraphicsDropShadowEffect(w)
    effect.setBlurRadius(blur)
    effect.setColor(QColor(29, 49, 88, alpha))
    effect.setOffset(0, offset)
    w.setGraphicsEffect(effect)


def button(text, action, style="text"):
    b = QPushButton(text)
    b.setFont(font(14))
    b.setCursor(HAND)
    b.setFixedHeight(38 if style == "outlined" else 28)
    b.setStyleSheet(
        ("QPushButton{color:#32425D; background:white; border:1px solid #D6DEEA;"
         "border-radius:8px; padding:0 16px;}" if style == "outlined" else
         "QPushButton{color:#3062DB; background:transparent; border:none; padding:0 6px; border-radius:5px;}")
        + "QPushButton:hover,QPushButton:focus{color:#245CEA;background:#EFF5FF;border-color:#ADC6FF;}"
          "QPushButton:pressed{background:#E1EBFF;} QPushButton:disabled{color:#A7B0BF;}")
    b.clicked.connect(action)
    return b


class SymbolButton(QPushButton):
    def __init__(self, name, title, action, width=32):
        super().__init__()
        self.name = name
        self.setFixedSize(width, 32)
        self.setCursor(HAND)
        self.setToolTip(title)
        self.setAccessibleName(title)
        self.clicked.connect(action)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        hover = self.isEnabled() and (self.underMouse() or self.hasFocus())
        if hover:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#DFEAFF" if self.isDown() else "#EFF4FC"))
            p.drawRoundedRect(QRectF(self.rect()), 6, 6)
        icon(p, self.name, self.width()/2, self.height()/2, 20,
             BLUE if hover else TEXT if self.isEnabled() else "#BFCCDD")


class DateButton(QPushButton):
    def __init__(self, action):
        super().__init__()
        self.setCursor(HAND)
        self.setFixedSize(228, 38)
        self.clicked.connect(action)
        self.opened = False

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        active = self.opened or self.underMouse() or self.hasFocus()
        p.setPen(stroke(BLUE if active else "#D6DEEA", 1))
        p.setBrush(QColor("#F8FAFF" if active else "white"))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(.5,.5,-.5,-.5), 8, 8)
        icon(p, "calendar", 21, 19, 19, BLUE if active else TEXT)
        p.setFont(font(15))
        p.setPen(QColor(INK))
        p.drawText(self.rect(), ALIGN.AlignCenter, self.text())
        icon(p, "up" if self.opened else "down", self.width()-19, 19, 17, SUB)


def clock_time(index):
    minutes = round(HOURS[index] * 60)
    return f"{minutes//60:02d}:{minutes%60:02d}"


def plot_line(p, points, color, floor, weight, fill):
    path = QPainterPath(points[0])
    for point in points[1:]:
        path.lineTo(point)
    area = QPainterPath(path)
    area.lineTo(points[-1].x(), floor)
    area.lineTo(points[0].x(), floor)
    grad = QLinearGradient(0, path.boundingRect().top(), 0, floor)
    grad.setColorAt(0, tint(color, fill))
    grad.setColorAt(1, tint(color, 1))
    p.fillPath(area, grad)
    p.strokePath(path, stroke(color, weight))


class Channel(QCheckBox):
    def __init__(self, index):
        super().__init__(CHANNELS[index])
        self.color = COLORS[index]
        self.reading_color = READING_COLORS[index]
        self.values = []
        self.setCursor(HAND)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setChecked(index < 2)
        shadow(self, 10, 12, 2)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        small = w < 162
        pad = 12 if small else 16
        active = self.isChecked()
        hover = self.underMouse() or self.hasFocus()
        edge = self.color if active or hover else BORDER
        box = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(stroke(edge, 2 if self.hasFocus() else 1.5 if active else 1))
        p.setBrush(QColor("white"))
        p.drawRoundedRect(box, 12, 12)
        if active:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(tint(self.color, 22 if hover else 13))
            p.drawRoundedRect(box, 12, 12)
        top = round(h * .275)
        p.setPen(QColor(INK if active else TEXT))
        p.setFont(font(14 if small else 15, True))
        p.drawText(QRectF(pad, top-14, w-2*pad-18, 28), ALIGN.AlignVCenter, self.text())
        cx = w-pad-9
        p.setPen(stroke(self.color if active or hover else "#BFCCDC", 1.45))
        p.setBrush(QColor(self.color if active else "white"))
        p.drawRoundedRect(QRectF(cx-8.5, top-8.5, 17, 17), 4, 4)
        if active:
            p.setPen(stroke("white", 2))
            p.drawPolyline(QPointF(cx-4, top), QPointF(cx-1.3,top+3), QPointF(cx+4.6,top-3.2))

        baseline = round(h*.69) + (8 if small else 10)
        p.setPen(QColor(self.reading_color if active else "#53647C"))
        p.setFont(font(25 if small else 30, True, True))
        reading = f"{self.values[-1]:.1f}"
        p.drawText(pad-1, baseline, reading)
        unit = pad + p.fontMetrics().horizontalAdvance(reading) + 3
        p.setFont(font(14 if small else 16, False, True))
        p.drawText(unit, baseline-1, "°C")
        left = unit + (24 if small else 29)
        width = w-pad-left
        if width >= 28:
            floor = baseline + 3
            low, high = min(self.values), max(self.values)
            indices = list(range(0,len(self.values),4)) + [len(self.values)-1]
            points = [QPointF(left + i*width/(len(self.values)-1),
                              floor-3-(self.values[i]-low)/(high-low)*h*.235) for i in indices]
            plot_line(p, points, self.color if active else "#AAB9CE", floor, 1.6, 45)


class Legend(QWidget):
    def __init__(self, channels):
        super().__init__()
        self.channels = channels

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        active = [c for c in self.channels if c.isChecked()]
        x, y = 0, self.height()/2
        advance = min(122, self.width()/max(len(active), 1))
        p.setFont(font(12 if advance < 95 else 13 if advance < 104 else 14))
        for channel in active:
            p.setPen(stroke(channel.color, 2.5))
            sample_width = 16 if advance < 105 else 22
            p.drawLine(QPointF(x+2,y), QPointF(x+sample_width,y))
            p.setBrush(QColor("white"))
            p.drawEllipse(QPointF(x+1+sample_width/2,y), 3.7, 3.7)
            p.setPen(QColor(TEXT))
            p.drawText(QRectF(x+sample_width+7,0,advance-sample_width-7,self.height()), ALIGN.AlignVCenter, channel.text())
            x += advance


class Plot(QWidget):
    def __init__(self, channels):
        super().__init__()
        self.channels = channels
        self.period = 0
        self.cursor_pos = None
        self.setMouseTracking(True)

    def mouseMoveEvent(self, event):
        self.cursor_pos = event.position()
        self.update()

    def leaveEvent(self, event):
        self.cursor_pos = None
        self.update()

    def paintEvent(self, event):
        active = [c for c in self.channels if c.isChecked()]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not active:
            p.setFont(font(16))
            p.setPen(QColor(SUB))
            p.drawText(self.rect(), ALIGN.AlignCenter, "请勾选监测通道以查看温度曲线")
            return
        start, end = ((0,24),(0,12),(12,24))[self.period]
        first, last = start*12, min(end*12, len(HOURS)-1)
        data = [c.values[first:last+1] for c in active]
        bottom = math.floor((min(map(min, data))-1.5)/5)*5
        top = math.ceil((max(map(max, data))+1.5)/5)*5
        plot = QRectF(71, 17, self.width()-113, self.height()-70)
        step = 5
        if (top-bottom)*6 > plot.height():
            step = 10
            top = math.ceil(top/step)*step
            bottom = math.floor(bottom/step)*step

        def x(hour):
            return plot.left() + plot.width()*(hour-start)/(end-start)

        def y(value):
            return plot.bottom() - plot.height()*(value-bottom)/(top-bottom)

        p.setFont(font(13, numeric=True))
        grid = stroke("#DCE4EE", 1)
        grid.setDashPattern([4, 5])
        for temp in range(bottom, top+1, step):
            yy = y(temp)
            p.setPen(QColor(SUB))
            p.drawText(QRectF(0,yy-14,plot.left()-15,28), ALIGN.AlignRight | ALIGN.AlignVCenter, f"{temp} °C")
            p.setPen(grid if temp != bottom else stroke("#D8E0EB", 1))
            p.drawLine(QPointF(plot.left(), yy), QPointF(plot.right(), yy))
        for hour in range(start,end+1,(end-start)//12):
            xx = x(hour)
            p.setPen(QColor(SUB))
            p.drawText(QRectF(xx-30,plot.bottom()+11,60,24), ALIGN.AlignCenter, f"{hour:02d}:00")
            if start < hour < end:
                p.setPen(stroke("#EEF2F8", 1))
                p.drawLine(QPointF(xx,plot.top()),QPointF(xx,plot.bottom()))
        for c in reversed(active):
            points = [QPointF(x(HOURS[i]),y(c.values[i])) for i in range(first,last+1)]
            plot_line(p, points, c.color, plot.bottom(), 2.45 if len(active)<=3 else 2.1, 32 if len(active)<=2 else 12)
            p.setPen(stroke("white", 1.7))
            p.setBrush(QColor(c.color))
            p.drawEllipse(points[-1], 4.7, 4.7)

        if self.cursor_pos and plot.contains(self.cursor_pos):
            relative = (self.cursor_pos.x()-plot.left())/plot.width()
            index = min(last, first+round(relative*12*(end-start)))
            xx = x(HOURS[index])
            p.setPen(QPen(QColor("#8493AC"),1,Qt.PenStyle.DashLine))
            p.drawLine(QPointF(xx,plot.top()),QPointF(xx,plot.bottom()))
            p.setBrush(QColor("white"))
            for c in active:
                p.setPen(stroke(c.color,2.5))
                p.drawEllipse(QPointF(xx,y(c.values[index])),4,4)
            height = 44 + len(active)*27
            left = xx+16 if xx+216 < plot.right() else xx-216
            pos = max(plot.top(), min(plot.bottom()-height,self.cursor_pos.y()-height/2))
            p.translate(left,pos)
            rect = QRectF(0,0,200,height)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(tint("#17273F",242))
            p.drawRoundedRect(rect,9,9)
            p.setPen(QColor("white"))
            p.setFont(font(15,True,True))
            p.drawText(14,24,clock_time(index))
            for row, c in enumerate(active):
                center = 45 + row*27
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(c.color))
                p.drawEllipse(QPointF(18,center),4,4)
                p.setPen(QColor("white"))
                p.setFont(font(13))
                p.drawText(QRectF(31,center-12,88,24), ALIGN.AlignVCenter,c.text())
                p.setFont(font(14,True,True))
                p.drawText(QRectF(110,center-12,76,24),ALIGN.AlignRight|ALIGN.AlignVCenter,
                           f"{c.values[index]:.1f} °C")


def divider(height=18):
    line = QFrame()
    line.setFixedSize(1,height)
    line.setStyleSheet("background:#DFE5EF;")
    return line


class Chart(QFrame):
    def __init__(self, channels, expand):
        super().__init__()
        surface(self)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(1,0,1,0)
        outer.setSpacing(0)
        header = QHBoxLayout()
        header.setContentsMargins(23,18,18,14)
        header.setSpacing(18)
        header.addWidget(label("温度趋势",18,bold=True))
        header.addWidget(divider())
        self.legend = Legend(channels)
        header.addWidget(self.legend,1)

        segment = QFrame()
        segment.setObjectName("period")
        segment.setStyleSheet("""
            #period {background:#F0F3F8; border-radius:8px;}
            QPushButton {color:#64748C; border:none; border-radius:6px; background:transparent;}
            QPushButton:hover, QPushButton:focus {color:#225EF0;}
            QPushButton:checked {background:white; color:#2361EF; border:1px solid #E1E7F0;}
        """)
        self.group = QButtonGroup(self)
        choices = QHBoxLayout(segment)
        choices.setContentsMargins(3,3,3,3)
        choices.setSpacing(0)
        for i,name in enumerate(("全天","上午","下午")):
            b = QPushButton(name)
            b.setCheckable(True)
            b.setChecked(i==0)
            b.setCursor(HAND)
            b.setFont(font(13))
            b.setFixedSize(54,30)
            self.group.addButton(b,i)
            choices.addWidget(b)
        self.group.idClicked.connect(self.set_period)
        header.addWidget(segment)
        self.expand = SymbolButton("expand","放大图表",expand)
        header.addWidget(self.expand)
        outer.addLayout(header)
        self.plot = Plot(channels)
        outer.addWidget(self.plot,1)

    def set_period(self, period):
        self.plot.period = period
        self.plot.update()

    def refresh(self):
        self.legend.update()
        self.plot.update()


def month_shift(day, count):
    index = (day.year-1)*12+day.month-1+count
    if not 0 <= index < 9999*12:
        return day
    year, month = index//12 + 1, index%12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year,month)[1]))


class Calendar(QFrame):
    chosen = pyqtSignal(object)

    def __init__(self, parent):
        super().__init__(parent)
        surface(self)
        shadow(self,30,48,7)
        self.setFixedSize(364, 366)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(17,15,17,14)
        layout.setSpacing(8)
        nav = QHBoxLayout()
        nav.setSpacing(2)
        self.caption = label("",16,bold=True)
        self.caption.setAlignment(ALIGN.AlignCenter)
        self.arrows = {}
        for name, title, amount in (("prevyear","上一年",-12),("prev","上个月",-1),
                                    ("next","下个月",1),("nextyear","下一年",12)):
            if amount == 1:
                nav.addWidget(self.caption,1)
            b = SymbolButton(name,title,lambda _,delta=amount: self.show_month(month_shift(self.day,delta)))
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            nav.addWidget(b)
            self.arrows[amount] = b
        layout.addLayout(nav)
        grid = QGridLayout()
        grid.setSpacing(0)
        for i, name in enumerate(DAYS):
            w = label(name,13,SUB)
            w.setAlignment(ALIGN.AlignCenter)
            w.setFixedHeight(30)
            grid.addWidget(w,0,i)
        self.cells = []
        for i in range(42):
            b = QPushButton()
            b.setFont(font(14,numeric=True))
            b.setFixedSize(36,36)
            b.setCursor(HAND)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.clicked.connect(lambda _,cell=b: self.chosen.emit(cell.day))
            self.cells.append(b)
            grid.addWidget(b,i//7+1,i%7,ALIGN.AlignCenter)
        layout.addLayout(grid,1)
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet("background:#E6EBF2")
        layout.addWidget(line)
        bottom = QHBoxLayout()
        self.selection = label("",13,SUB)
        bottom.addWidget(self.selection,1)
        bottom.addWidget(button("今天",lambda: self.chosen.emit(date.today())))
        layout.addLayout(bottom)
        self.hide()

    def open(self, day):
        self.selected = day
        self.selection.setText(f"已选  {day.isoformat()}")
        self.show_month(day)
        self.show()
        self.raise_()
        self.setFocus()

    def show_month(self, day, keyboard=False):
        self.day = day
        self.caption.setText(f"{day.year} 年 {day.month} 月")
        first = day.replace(day=1)
        start = first.toordinal()-first.weekday()
        for delta, b in self.arrows.items():
            b.setEnabled(month_shift(day, delta) != day)
        for i,b in enumerate(self.cells):
            if start+i > date.max.toordinal():
                b.hide()
                continue
            b.show()
            d = b.day = date.fromordinal(start+i)
            b.setText(str(d.day))
            b.setAccessibleName(d.isoformat())
            bg, fg, edge = "white", INK if d.month == day.month else "#ABB7CA", "transparent"
            if d == date.today():
                edge, fg = BLUE, BLUE
            if keyboard and d == day:
                bg, edge = "#E8F1FF", BLUE
            if d == self.selected:
                bg, fg = BLUE,"white"
            hover = "#215BEA" if d == self.selected else "#EDF3FF"
            b.setStyleSheet(f"QPushButton {{background:{bg}; color:{fg}; border:1px solid {edge}; border-radius:9px;}}"
                            f"QPushButton:hover {{background:{hover};}}")

    def keyPressEvent(self, event):
        key = event.key()
        shifts = {Qt.Key.Key_Left:-1,Qt.Key.Key_Right:1,Qt.Key.Key_Up:-7,Qt.Key.Key_Down:7}
        if key in shifts:
            ordinal = self.day.toordinal()+shifts[key]
            if 1 <= ordinal <= date.max.toordinal():
                self.show_month(date.fromordinal(ordinal),True)
        elif key in (Qt.Key.Key_Return,Qt.Key.Key_Enter,Qt.Key.Key_Space):
            self.chosen.emit(self.day)
        elif key in (Qt.Key.Key_PageUp,Qt.Key.Key_PageDown):
            self.show_month(month_shift(self.day, -1 if key==Qt.Key.Key_PageUp else 1),True)
        else:
            super().keyPressEvent(event)


class Logo(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(40,40)

    def paintEvent(self,event):
        icon(QPainter(self),"logo",20,20,38,"white")


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("设备温度监测")
        self.setObjectName("window")
        self.setStyleSheet("#window{background:#F4F7FB;}")
        self.setMinimumSize(920,590)
        self.resize(1180,760)
        pix = QPixmap(64,64)
        pix.fill(Qt.GlobalColor.transparent)
        icon(QPainter(pix),"logo",32,32,64,"white")
        self.setWindowIcon(QIcon(pix))
        root = QVBoxLayout(self)
        root.setContentsMargins(0,0,0,0)
        root.setSpacing(0)
        self.bar = QFrame()
        self.bar.setObjectName("bar")
        self.bar.setStyleSheet("#bar{background:white; border-bottom:1px solid #E0E6F0;}")
        self.nav = QHBoxLayout(self.bar)
        self.nav.setSpacing(10)
        self.nav.addWidget(Logo())
        self.nav.addWidget(label("设备温度监测",22,bold=True))
        self.nav.addStretch()
        self.previous = SymbolButton("prev","前一天",lambda: self.set_date(self.day-timedelta(days=1)))
        self.following = SymbolButton("next","后一天",lambda: self.set_date(self.day+timedelta(days=1)))
        self.date_button = DateButton(self.toggle_calendar)
        self.nav.addWidget(self.previous)
        self.nav.addWidget(self.date_button)
        self.nav.addWidget(self.following)
        self.nav.addWidget(button("今天",lambda: self.set_date(date.today()),"outlined"))
        root.addWidget(self.bar)

        self.content = QVBoxLayout()
        root.addLayout(self.content,1)
        self.selector = QWidget()
        selection = QVBoxLayout(self.selector)
        selection.setContentsMargins(0,0,0,0)
        selection.setSpacing(12)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(label("监测通道",18,bold=True))
        self.count = label("",13,BLUE,True)
        self.count.setStyleSheet("background:#E5EDFF; color:#2D62D9; border-radius:10px; padding:0 9px")
        self.count.setFixedHeight(22)
        row.addWidget(self.count)
        row.addSpacing(3)
        row.addWidget(divider(15))
        clock = QLabel()
        pix = QPixmap(36,36)
        pix.fill(Qt.GlobalColor.transparent)
        icon(QPainter(pix),"clock",18,18,34,SUB)
        pix.setDevicePixelRatio(2)
        clock.setPixmap(pix)
        row.addWidget(clock)
        row.addSpacing(-6)
        row.addWidget(label("最新温度  " + clock_time(-1),14,SUB))
        row.addStretch()
        self.select_all = button("全选",lambda: self.check_all(True))
        self.clear = button("清空",lambda: self.check_all(False))
        row.addWidget(self.select_all)
        row.addWidget(divider(14))
        row.addWidget(self.clear)
        selection.addLayout(row)
        self.tiles = QHBoxLayout()
        self.channels = [Channel(i) for i in range(len(CHANNELS))]
        for c in self.channels:
            self.tiles.addWidget(c,1)
            c.toggled.connect(self.refresh)
        selection.addLayout(self.tiles,1)
        self.content.addWidget(self.selector)
        self.chart = Chart(self.channels,self.toggle_chart)
        self.content.addWidget(self.chart,1)
        self.calendar = Calendar(self)
        self.calendar.chosen.connect(self.set_date)
        self.escape = QShortcut(QKeySequence("Esc"), self)
        self.escape.activated.connect(self.cancel)
        self.set_date(DEFAULT_DATE)
        self.setFocus()

    def check_all(self, checked):
        for c in self.channels:
            c.setChecked(checked)

    def refresh(self):
        count = sum(c.isChecked() for c in self.channels)
        self.count.setText(f"{count} / {len(self.channels)}")
        self.select_all.setEnabled(count<len(self.channels))
        self.clear.setEnabled(count>0)
        self.chart.refresh()

    def set_date(self, day):
        self.close_calendar()
        self.day = day
        self.previous.setEnabled(day>date.min)
        self.following.setEnabled(day<date.max)
        self.date_button.setText(f"{day.year:04d}年{day.month:02d}月{day.day:02d}日  周{DAYS[day.weekday()]}")
        for c in self.channels:
            c.values = series(day,c.text())
            c.setAccessibleDescription(f"最新温度 {c.values[-1]:.1f} °C")
            c.update()
        self.refresh()

    def toggle_chart(self):
        large = self.selector.isVisible()
        self.selector.setVisible(not large)
        b = self.chart.expand
        b.name = "collapse" if large else "expand"
        b.setToolTip("还原图表" if large else "放大图表")
        b.setAccessibleName(b.toolTip())
        b.update()

    def cancel(self):
        if self.calendar.isVisible():
            self.close_calendar()
        elif self.selector.isHidden():
            self.toggle_chart()

    def position_calendar(self):
        anchor = self.date_button.mapTo(self, QPoint(0,self.date_button.height()))
        margin = self.nav.contentsMargins().right()
        pair_width = (self.width() - 2 * margin - 2 * self.tiles.spacing()) / 3
        self.calendar.setFixedWidth(max(320, min(380, round(pair_width))))
        self.calendar.move(self.width()-margin-self.calendar.width(), anchor.y()+8)

    def open_calendar(self):
        QApplication.instance().installEventFilter(self)
        self.position_calendar()
        self.date_button.opened = True
        self.date_button.update()
        self.calendar.open(self.day)

    def toggle_calendar(self):
        if self.calendar.isVisible():
            self.close_calendar()
        else:
            self.open_calendar()

    def close_calendar(self):
        QApplication.instance().removeEventFilter(self)
        self.calendar.hide()
        self.date_button.opened = False
        self.date_button.update()

    def eventFilter(self, obj, event):
        if self.calendar.isVisible():
            if event.type()==QEvent.Type.MouseButtonPress:
                pos = self.mapFromGlobal(event.globalPosition().toPoint())
                if not self.calendar.geometry().contains(pos) and not self.date_button.rect().contains(self.date_button.mapFrom(self,pos)):
                    self.close_calendar()
            elif obj is self and event.type()==QEvent.Type.WindowDeactivate:
                self.close_calendar()
        return False

    def resizeEvent(self, event):
        compact = self.width() < 1060
        short = self.height() < 700
        margin = 20 if compact else 28
        gap = 16 if short else 22
        self.nav.setContentsMargins(margin,0,margin,0)
        self.bar.setFixedHeight(70 if short else 80)
        self.content.setContentsMargins(margin,gap-2,margin,gap+2)
        self.content.setSpacing(gap)
        self.selector.setFixedHeight(136 if short else 150)
        self.tiles.setSpacing(10 if compact else 14)
        super().resizeEvent(event)
        if self.calendar.isVisible():
            self.position_calendar()


def create_window():
    return Window()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setFont(font(14))
    window = create_window()
    window.show()
    sys.exit(app.exec())

"""Checks for the two official-skill deliveries. Run from their respective result directories."""
import os,sys
from pathlib import Path
from datetime import timedelta

os.environ['QT_QPA_PLATFORM']='offscreen:configfile=screen.json'
os.environ['QT_SCALE_FACTOR']='1'
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path.cwd()))
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QFontDatabase,QFont
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
import main,fixture
app=QApplication([])
app.setQuitOnLastWindowClosed(False)
for font in ('segoeui.ttf','seguisb.ttf','segoeuib.ttf','msyh.ttc','msyhbd.ttc'):
    QFontDatabase.addApplicationFont(str(Path(os.environ['WINDIR'])/'Fonts'/font))
app.setFont(QFont("Microsoft YaHei UI",10))

def window(width,height):
    w=main.create_window()
    w.resize(width,height)
    w.show()
    QTest.qWait(330)
    r=w.trend.plot_rect() if hasattr(w,'trend') else w.chart.plot_area()
    print('axes',w.width(),w.height(),r.width(),r.height(),round(100*r.width()*r.height()/w.width()/w.height(),2),flush=True)
    return w

w=window(1180,760)
checks=w.channels if hasattr(w,'channels') else w.cards
picker=w.bar.pick if hasattr(w,'bar') else w.date_button
def check(day,active):
    assert w.day==day, w.day
    assert [i for i,c in enumerate(checks) if c.isChecked()]==active
    values=w.readings if hasattr(w,'readings') else [c.data for c in checks]
    assert len(values)==len(fixture.CHANNELS)==6
    for name,readings in zip(fixture.CHANNELS,values):
        assert list(readings)==fixture.series(day,name)
def calendar():
    QTest.mouseClick(picker,Qt.MouseButton.LeftButton)
    QTest.qWait(170)
    popup=w.popup if hasattr(w,'popup') else w.calendar
    assert popup.isVisible()
    return popup

day=fixture.DEFAULT_DATE
check(day,[0,1])
for i in (4,1):
    QTest.mouseClick(checks[i],Qt.MouseButton.LeftButton)
    QTest.qWait(60)
check(day,[0,4])
popup=calendar()
QTest.keyClick(app.focusWidget() or popup,Qt.Key.Key_Escape)
QTest.qWait(90)
assert not popup.isVisible()
check(day,[0,4])
popup=calendar()
QTest.keyClick(app.focusWidget() or popup,Qt.Key.Key_Right)
QTest.qWait(90)
QTest.keyClick(app.focusWidget() or popup,Qt.Key.Key_Return)
QTest.qWait(110)
assert not popup.isVisible()
check(day+timedelta(days=1),[0,4])
w.close()
app.processEvents()
w=window(960,660)
w.close()
print('PASS',Path.cwd().name)

"""Smoke checks for the specific interfaces returned by the first three trials."""
import os, sys, json
from pathlib import Path
from datetime import timedelta
os.environ['QT_QPA_PLATFORM']='offscreen:configfile=screen.json'
os.environ['QT_SCALE_FACTOR']='1'
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path.cwd()))
from PyQt6.QtWidgets import QApplication
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFontDatabase,QFont
import main,fixture
app=QApplication([])
for font in ('segoeui.ttf','seguisb.ttf','segoeuib.ttf','msyh.ttc','msyhbd.ttc'):
    QFontDatabase.addApplicationFont(str(Path(os.environ['WINDIR'])/'Fonts'/font))
app.setFont(QFont("Microsoft YaHei UI",10))
w=main.create_window()
w.resize(1180,760)
w.show()
QTest.qWait(120)
def measure():
    if hasattr(w,'plot'):
        r=w.plot.area
    elif hasattr(w.chart,'plot') and callable(w.chart.plot):
        r=w.chart.plot()
    else:
        r=w.chart.plot.rect().adjusted(71,17,-42,-53)
    print(w.width(),w.height(),int(r.width()),int(r.height()),round(100*r.width()*r.height()/w.width()/w.height(),2))
measure()
def selected():
    return [i for i,b in enumerate(w.channels) if b.isChecked()]
def data():
    if hasattr(w,'data'): return w.data
    return [c.values for c in w.channels]
def verify(day):
    assert w.day==day
    sets = list(data())
    assert len(sets)==6
    for channel, readings in zip(fixture.CHANNELS,sets):
        assert list(readings)==fixture.series(day,channel)
verify(fixture.DEFAULT_DATE)
assert selected()==[0,1]
for index in [4,1]:
    QTest.mouseClick(w.channels[index],Qt.MouseButton.LeftButton)
    QTest.qWait(70)
assert selected()==[0,4], selected()
pop=getattr(w,'calendar',None) or w.popup
def open_date():
    QTest.mouseClick(w.date_button,Qt.MouseButton.LeftButton)
    QTest.qWait(130)
    assert pop.isVisible()
    return QApplication.focusWidget() or pop
focus=open_date()
QTest.keyClick(focus,Qt.Key.Key_Escape)
QTest.qWait(80)
assert not pop.isVisible()
verify(fixture.DEFAULT_DATE)
focus=open_date()
QTest.keyClick(focus,Qt.Key.Key_Right)
QTest.qWait(80)
QTest.keyClick(QApplication.focusWidget() or pop,Qt.Key.Key_Return)
QTest.qWait(130)
assert not pop.isVisible()
verify(fixture.DEFAULT_DATE+timedelta(days=1))
assert selected()==[0,4]
w.close()
app.processEvents()
w=main.create_window()
w.resize(960,660)
w.show()
QTest.qWait(280)
measure()
w.close()
print('PASS',Path.cwd().name)

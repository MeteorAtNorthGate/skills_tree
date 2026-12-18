"""Same offscreen Qt renderer for every delivery. Captures in-window and native popup widgets."""
import os, sys
os.environ.update(QT_QPA_PLATFORM="offscreen", QT_SCALE_FACTOR="1")
from pathlib import Path
from PyQt6.QtCore import QTimer, QPoint, Qt
from PyQt6.QtGui import QFontDatabase, QFont, QPainter
from PyQt6.QtWidgets import QApplication
from PyQt6.QtTest import QTest
import main
out=Path(sys.argv[1] if len(sys.argv)>1 else "preview")
out.mkdir(exist_ok=True)
app=QApplication.instance() or QApplication([])
app.setQuitOnLastWindowClosed(False)
for font in ("segoeui.ttf","seguisb.ttf","segoeuib.ttf","msyh.ttc","msyhbd.ttc"):
    QFontDatabase.addApplicationFont(str(Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"/font))
app.setFont(QFont("Microsoft YaHei UI",10))
w=main.create_window()
w.move(0,0)
w.resize(1180,760)
w.show()
QTest.qWait(350)
def save(name):
    img=w.grab()
    p=QPainter(img)
    for pop in QApplication.topLevelWidgets():
        if pop is w or not pop.isVisible() or pop.windowType()==Qt.WindowType.ToolTip: continue
        xy=w.mapFromGlobal(pop.mapToGlobal(QPoint()))
        p.drawPixmap(xy,pop.grab())
        print("popup",type(pop).__name__,xy,pop.size(),flush=True)
    p.end()
    if not img.save(str(out/(name+".png"))): raise RuntimeError("capture failed")
    print(name,img.width(),img.height(),flush=True)
save("main")
def grab_popup():
    save("calendar")
    # A nested menu or modal dialog may be running its own event loop.
    for pop in QApplication.topLevelWidgets():
        if pop is not w and pop.isVisible(): pop.close()
QTimer.singleShot(440,grab_popup)
w.open_calendar()
QTest.qWait(620)
w.close()
app.processEvents()
w=main.create_window()
w.resize(960,660)
w.show()
QTest.qWait(280)
save("narrow")
w.close()

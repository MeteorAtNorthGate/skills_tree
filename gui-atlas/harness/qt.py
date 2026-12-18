"""Offscreen capture, including a narrow window."""
import os
from pathlib import Path
os.environ.update(QT_QPA_PLATFORM="offscreen",QT_SCALE_FACTOR="1")
from PyQt6.QtGui import QFontDatabase,QFont
from PyQt6.QtWidgets import QApplication, QLabel, QAbstractButton
from PyQt6.QtTest import QTest
import json
import main
app = QApplication.instance() or QApplication([])
for filename in ('msyh.ttc','msyhbd.ttc','segoeui.ttf','seguisb.ttf','consola.ttf'):
    QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+filename)
app.setFont(QFont('Microsoft YaHei UI',10))
out=Path("preview")
out.mkdir(exist_ok=True)
w=main.create_window()
w.show()
report={}
for label,width,height in [('desktop',1440,900), ('desktop-small',1040,720)]:
    w.resize(width,height)
    QTest.qWait(400)
    pixmap=w.grab()
    assert pixmap.save(str(out/(label+'.png')))
    risks=[]
    for widget in w.findChildren((QLabel,QAbstractButton)):
        if not widget.isVisible() or not widget.text() or widget.text().startswith('<'):continue
        if isinstance(widget,QLabel) and (widget.wordWrap() or widget.pixmap() and not widget.pixmap().isNull()):continue
        space=widget.contentsRect().width()
        need=widget.fontMetrics().horizontalAdvance(widget.text())
        if need>space+3:risks.append([widget.text()[:45],need,space])
    report[label]={"size":[pixmap.width(),pixmap.height()],"check_text":risks[:20]}
    print(label,report[label],flush=True)
(out/'desktop.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
w.hide()

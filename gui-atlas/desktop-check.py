"""Exercise visible Qt controls on local examples. Run in a sandbox after reviewing sources."""
import argparse
import json
import traceback
from uuid import uuid4
import os
from pathlib import Path
import re
import sys
from common import LABS,save

os.environ.update(QT_QPA_PLATFORM="offscreen",QT_SCALE_FACTOR="1")
from PyQt6.QtWidgets import (QApplication, QAbstractButton, QLabel, QLineEdit, QSpinBox, QTableView,
                             QMessageBox, QDialog, QAbstractSpinBox, QFileDialog)
from PyQt6.QtGui import QFont,QFontDatabase
from PyQt6.QtCore import Qt,QTimer
from PyQt6.QtTest import QTest


def run(lab):
    folder=lab/"app"
    os.chdir(folder)
    sys.path.insert(0,str(folder))
    import main
    def error_hook(exc,value,tb):
        traceback.print_exception(exc,value,tb)
        sys.stderr.flush()
        os._exit(1)
    sys.excepthook=error_hook
    app=QApplication.instance() or QApplication([])
    for font in ("msyh.ttc","msyhbd.ttc","segoeui.ttf","seguisb.ttf","consola.ttf"):
        QFontDatabase.addApplicationFont("C:/Windows/Fonts/"+font)
    app.setFont(QFont("Microsoft YaHei UI",10))
    w=main.create_window()
    w.resize(1440,900)
    w.show()
    QTest.qWait(400)
    evidence={"checks":[],"dialogs":[]}
    def check_dialog():
        dialog=app.activeModalWidget()
        if isinstance(dialog,QFileDialog) and (dialog.acceptMode()==QFileDialog.AcceptMode.AcceptSave or file.exists()):
            dialog.setDirectory(str(lab))
            dialog.selectFile(file.name)
            editor=dialog.findChild(QLineEdit,"fileNameEdit")
            if editor is not None:
                editor.setText(str(file))
            if dialog.selectedFiles() and Path(dialog.selectedFiles()[0])==file:
                dialog.accept()
            else:
                dialog.reject()
            return
        if isinstance(dialog,QMessageBox):
            evidence["dialogs"].append(dialog.text()[:120])
            for choice in ("Yes","Ok","Discard","Cancel"):
                button=dialog.button(getattr(QMessageBox.StandardButton,choice))
                if button:
                    button.click()
                    return
            dialog.reject()
        elif isinstance(dialog,QDialog):
            evidence["dialogs"].append(dialog.windowTitle())
            if file.exists() and dialog.windowTitle()=="打开新项目？":
                dialog.accept()
            else:
                dialog.reject()
    timer=QTimer()
    timer.timeout.connect(check_dialog)
    timer.start(120)
    def visible(kind):
        return [widget for widget in w.findChildren(kind) if widget.isVisible()]
    def button_text(b):
        return " ".join([b.text(),b.accessibleName(),b.toolTip()]).replace("&","").strip()
    def button(pattern):
        return next((b for b in visible(QAbstractButton) if b.isEnabled() and re.search(pattern,button_text(b))),None)
    def models():
        for key in ("structure","project","document","stack","data","model","state","sample","doc","s","config","design"):
            yield getattr(w,key,None)
    def rows():
        counts=[t.model().rowCount() for t in visible(QTableView) if t.model()]
        if not counts:
            for model in (w,*models()):
                items=getattr(model,"layers",None)
                if isinstance(items,(tuple,list)):
                    return [len(items)]
        return counts
    def readout():
        return " ".join(text.text() for text in visible(QLabel))
    def enter(editor,value):
        editor.setFocus()
        editor.selectAll()
        QTest.keyClicks(editor,str(value))
        QTest.keyClick(editor,Qt.Key.Key_Return)
        QTest.qWait(400)
    def click(btn):
        QTest.mouseClick(btn,Qt.MouseButton.LeftButton)
        QTest.qWait(400)
    def total():
        for model in models():
            for name in ("total_nm","total","total_thickness","total_thickness_nm"):
                value=getattr(model,name,None)
                if type(value) in (float,int):
                    return round(value,5)
    file=lab/f"probe-{uuid4().hex}.json"
    QFileDialog.getSaveFileName=lambda *a,**kw:(str(file),"JSON")
    QFileDialog.getOpenFileName=lambda *a,**kw:(str(file),"JSON") if file.exists() else ("","")
    evidence["buttons"]=[button_text(b) for b in visible(QAbstractButton)]
    evidence["initial_rows"]=rows()
    evidence["initial_totals"]=[v for v in ["19.5","585"] if v in readout()]
    editors=visible(QSpinBox)+[ed for ed in visible(QLineEdit) if not isinstance(ed.parent(),QAbstractSpinBox)]
    evidence["editable"]=[ed.text() for ed in editors]
    repeat=next((ed for ed in editors if re.fullmatch(r"\s*30(?:\s*(?:次|×|周期))?\s*",ed.text())),None)
    if repeat is not None:
        enter(repeat,31)
        if "604.5" in readout() or total()==604.5:
            evidence["checks"].append("31 periods -> 604.5 nm")
        exporter=button(r"保存|导出.*JSON")
        if exporter:
            click(exporter)
            if file.exists():
                payload=json.loads(file.read_text("utf-8-sig"))
                if any(v==31 for v in payload.values()):
                    evidence["checks"].append("JSON saved 31")
        enter(repeat,30)
        if "585" in readout() or total()==585:
            evidence["checks"].append("30 periods -> 585 nm")
        loader=button(r"打开结构|导入结构|读取结构|^打开|打开.*JSON")
        if loader and file.exists():
            click(loader)
            if "31" in repeat.text():
                evidence["checks"].append("JSON reopened 31")
                enter(repeat,30)
    plus=button(r"添加层|加层|新增层|添加一层|插入层|添加材料层|插入一层|增加层|新建层|增加一层|^添加|^新增|^插入|^[+＋]$")
    if plus:
        click(plus)
        evidence["after_add"]=rows()
        if 6 in evidence["initial_rows"] and 7 in rows():
            evidence["checks"].append("6 -> 7 layers")
        minus=button(r"删.*层|移除.*层|^删除|^删层|^[−-]$")
        if minus:
            click(minus)
            evidence["after_remove"]=rows()
            if 7 in evidence["after_add"] and 6 in rows():
                evidence["checks"].append("7 -> 6 layers")
    w.resize(1040,720)
    QTest.qWait(220)
    evidence["resized"]=[w.width(),w.height()]
    w.hide()
    save(lab/"desktop-check.json",evidence)
    print(lab.name,evidence["checks"],evidence["resized"],evidence["dialogs"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("batch")
    p.add_argument("name")
    args=p.parse_args()
    if not all(re.fullmatch("[a-z0-9-]+",s) for s in (args.batch,args.name)):
        p.error("Invalid lab")
    run(LABS/args.batch/args.name)

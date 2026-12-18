"""Render a 2 by 2 proof from unmodified captures for local visual review."""
import argparse
import os
import re
os.environ.update(QT_QPA_PLATFORM="offscreen",QT_SCALE_FACTOR="1")
from PyQt6.QtWidgets import QApplication, QLabel, QWidget, QGridLayout
from PyQt6.QtGui import QPixmap
from PyQt6.QtCore import Qt
from common import LABS, SHOTS


def sheet(name,batch):
    lab=LABS/batch/name
    frame=QWidget()
    frame.setStyleSheet("background:#d0d5d7;")
    grid=QGridLayout(frame)
    grid.setSpacing(6)
    grid.setContentsMargins(4,4,4,4)
    for i,shot in enumerate(SHOTS):
        img=QPixmap(str(lab/"app/preview"/(shot+".png")))
        assert not img.isNull(), shot
        label=QLabel()
        label.setPixmap(img.scaledToWidth(828,Qt.TransformationMode.SmoothTransformation))
        grid.addWidget(label,i//2,i%2)
    frame.adjustSize()
    assert frame.grab().save(str(lab/"proof.png"))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("batch")
    parser.add_argument("slugs",nargs="+")
    a=parser.parse_args()
    if not all(re.fullmatch("[a-z0-9-]+",name) for name in [a.batch,*a.slugs]):
        parser.error("Invalid case")
    app=QApplication([])
    for name in a.slugs:
        sheet(name,a.batch)

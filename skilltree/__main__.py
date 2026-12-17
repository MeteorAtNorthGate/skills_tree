import argparse
import os
from pathlib import Path
import sys

from PyQt6.QtGui import QFont, QFontDatabase, QPalette, QColor
from PyQt6.QtWidgets import QApplication

from .library import Layout
from .style import QSS
from .window import Window


def configure(app):
    app.setApplicationName("SkillTree")
    app.setStyle("Fusion")
    if sys.platform == "win32" and not QFontDatabase.families():
        # Offscreen Qt does not enumerate Windows fonts.
        fonts = Path(os.getenv("WINDIR", r"C:\Windows")) / "Fonts"
        for name in ("msyh.ttc", "msyhbd.ttc", "consola.ttf", "consolab.ttf", "segoeui.ttf", "segoeuib.ttf"):
            QFontDatabase.addApplicationFont(str(fonts / name))
    app.setFont(QFont("Microsoft YaHei UI", 10))
    palette = app.style().standardPalette()
    palette.setColor(QPalette.ColorRole.Highlight, QColor("#dce7ff"))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#173c96"))
    app.setPalette(palette)
    app.setStyleSheet(QSS)


def main():
    parser = argparse.ArgumentParser(description="SkillTree · 本地 Codex 技能编辑器")
    parser.add_argument("workspace", nargs="?", type=Path, help="要扫描和编辑的工作区")
    args = parser.parse_args()
    layout = Layout.default(args.workspace)
    if not layout.workspace.is_dir():
        parser.error(f"工作区不存在 · {layout.workspace}")
    app = QApplication([sys.argv[0]])
    configure(app)
    window = Window(layout)
    screen = app.primaryScreen().availableGeometry()
    window.resize(min(1390, screen.width() - 70), min(895, screen.height() - 80))
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

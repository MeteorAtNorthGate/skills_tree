"""Exercise the real PyQt widgets offscreen against disposable skill trees."""

import os
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QMessageBox

from skilltree.__main__ import configure
from skilltree.actions import Review, publish
from skilltree.storage import snapshot
from skilltree.merge import MergePlan
from skilltree.outline_actions import run
from skilltree.window import Window
from .support import Sandbox


class Windows(Sandbox):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        configure(cls.app)

    def setUp(self):
        super().setUp()
        self.local = self.example()
        self.official = self.example("official", self.layout.codex / "skills/.system")
        self.w = Window(self.layout)
        self.w.resize(1230, 750)
        self.w.show()
        self.addCleanup(self.close_window)
        self.ready()

    def ready(self):
        for _ in range(250):
            QTest.qWait(10)
            if not self.w.busy and self.w.skill:
                break
        self.assertFalse(self.w.busy)
        self.assertIsNotNone(self.w.skill)

    def close_window(self):
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Discard):
            self.w.close()
            self.w.deleteLater()
            self.app.processEvents()

    def click_node(self, node, double=False):
        tree = self.w.nav.tree
        tree.scrollToItem(node)
        self.app.processEvents()
        rect = tree.visualItemRect(node)
        self.assertTrue(rect.isValid())
        action = QTest.mouseDClick if double else QTest.mouseClick
        action(tree.viewport(), Qt.MouseButton.LeftButton, pos=rect.center())
        QTest.qWait(10)

    def test_heading_line_nested_method_and_history(self):
        w = self.w
        node = w.nav.files[self.local, "SKILL.md"]
        heading = next(n for n in w.nav.descendants(node) if n.text(0) == "B")
        self.click_node(heading)
        self.assertEqual(9, w.here()[2])
        w.search()
        QTest.keyClicks(w.nav.search, "run()")
        QTest.keyClick(w.nav.search, Qt.Key.Key_Return)
        self.assertEqual(("scripts/data.py", 2), w.here()[1:])
        w.nav.search.clear()
        QTest.qWait(180)
        self.assertTrue(w.nav.tree.currentItem().parent().isExpanded())
        self.assertEqual("Foo", w.nav.tree.currentItem().parent().text(0))
        w.back.click()
        self.assertEqual(("SKILL.md", 9), w.here()[1:])
        w.forward.click()
        self.assertEqual(("scripts/data.py", 2), w.here()[1:])

    def test_navigation_when_dirty(self):
        w = self.w
        initial = w.editor.toPlainText()
        w.editor.insertPlainText("x")
        self.assertTrue(w.dirty)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Cancel):
            self.assertFalse(w.open_file(w.skill, "scripts/data.py"))
        self.assertTrue(w.dirty)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Discard):
            self.assertTrue(w.open_file(w.skill, "scripts/data.py"))
        w.travel(False)
        self.assertEqual(initial, w.editor.toPlainText())
        self.assertFalse(w.dirty)

    def test_writes_undo_and_live_structure(self):
        w = self.w
        initial = w.editor.toPlainText()
        run(w, "rename", 9, "重命名")
        self.assertIn("## 重命名", w.editor.toPlainText())
        self.assertTrue(w.save_btn.isEnabled())
        w.editor.undo()
        w.flush()
        self.assertEqual(initial, w.editor.toPlainText())
        self.assertFalse(w.dirty)
        run(w, "child", 9, "新增")
        self.assertTrue(any(n.text(0) == "新增" for n in w.nav.descendants()))
        w.save_btn.click()
        self.assertIn("### 新增", (self.local / "SKILL.md").read_text(encoding="utf-8"))
        self.assertFalse(w.dirty)

    def test_external_change_prevents_overwrite(self):
        w = self.w
        w.editor.insertPlainText("mine")
        entry = self.local / "SKILL.md"
        entry.write_text("external")
        with patch.object(w, "warning") as warn:
            self.assertFalse(w.save())
            warn.assert_called_once()
        self.assertTrue(w.dirty)
        self.assertEqual(entry.read_text(), "external")

    def test_readonly_source_and_copy(self):
        w = self.w
        system = w.catalog.find(self.official)
        self.assertTrue(w.open_file(system, "SKILL.md"))
        self.assertTrue(w.editor.isReadOnly())
        self.assertFalse(w.publish_btn.isVisible())
        self.assertTrue(w.copy_btn.isVisible())
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            w.copy_btn.click()
        self.ready()
        self.assertTrue(w.skill.editable)
        self.assertEqual("override", w.skill.source)
        self.assertTrue((self.layout.workspace / "overrides/official/SKILL.md").is_file())

    def test_graph_preview_links_and_issues(self):
        w = self.w
        w.buttons.button(1).click()
        self.assertIn("script", w.preview.toPlainText())
        w.buttons.button(2).click()
        QTest.qWait(50)
        self.assertEqual(2, w.stack.currentIndex())
        self.assertFalse(w.inspector.isVisible())
        node = next(n for n in w.graph.scene.items() if getattr(n, "path", "") == "scripts/data.py")
        pos = w.graph.view.mapFromScene(node.sceneBoundingRect().center())
        QTest.mouseClick(w.graph.view.viewport(), Qt.MouseButton.LeftButton, pos=pos)
        QTest.qWait(40)
        self.assertEqual("scripts/data.py", w.rel)
        self.assertEqual(0, w.stack.currentIndex())
        w.inspector.clicked(w.inspector.lists[1].item(0))
        self.assertEqual(("SKILL.md", 7), w.here()[1:])
        w.editor.appendPlainText("[missing](lost.md)")
        QTest.qWait(350)
        self.assertIn("lost.md", w.inspector.lists[2].item(0).text())

    def test_find_and_narrow_layout(self):
        w = self.w
        w.resize(935, 610)
        self.app.processEvents()
        self.assertFalse(w.inspector.isVisible())
        w.find_btn.click()
        QTest.keyClicks(w.query, "middle")
        QTest.keyClick(w.query, Qt.Key.Key_Return)
        self.assertEqual("middle", w.editor.textCursor().selectedText())
        w.close_find()
        w.resize(1260, 750)
        self.app.processEvents()
        self.assertTrue(w.inspector.isVisible())

    def test_outline_canvas_collapse_expand_and_navigate(self):
        w = self.w
        w.buttons.button(3).click()
        QTest.qWait(50)
        canvas = w.structure
        self.assertGreater(len(canvas.boxes), 4)
        canvas.depth(1)
        self.assertEqual(3, len(canvas.boxes))
        canvas.depth(None)
        QTest.qWait(50)
        box = next(b for b in canvas.boxes if b.sym.title == "C")
        point = canvas.view.mapFromScene(box.sceneBoundingRect().center())
        QTest.mouseClick(canvas.view.viewport(), Qt.MouseButton.LeftButton, pos=point)
        QTest.qWait(40)
        self.assertEqual(0, w.stack.currentIndex())
        self.assertEqual(("SKILL.md", 13), w.here()[1:])

    def test_merge_dialog_blocks_unresolved_or_draft(self):
        plan = MergePlan("demo", {"a": b"base"}, {"a": b"mine"}, {"a": b"upstream"}).analyze(self.root)
        dialog = Review(self.w, "merge", "review", plan.local, plan.result, "OK", plan, plan.base)
        self.assertFalse(dialog.ok.isEnabled())
        dialog.resolve("local")
        self.assertTrue(dialog.ok.isEnabled())
        dialog.edit()
        self.assertFalse(dialog.ok.isEnabled())
        dialog.result.setPlainText("combined")
        dialog.mark.click()
        self.assertEqual(b"combined", plan.result["a"])
        self.assertTrue(dialog.ok.isEnabled())
        dialog.reject()

    def test_copy_review_merge_deploy_and_undo_from_window(self):
        w = self.w
        w.open_file(w.catalog.find(self.official), "SKILL.md")
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            w.copy_btn.click()
        self.ready()
        run(w, "rename", 9, "Local")
        w.save_btn.click()
        (self.official / "scripts/data.py").write_bytes(b"print(42)")
        w.rescan()
        self.ready()
        self.assertTrue(w.merge_btn.isVisible())
        reviews = []
        def accept():
            modal = self.app.activeModalWidget()
            if isinstance(modal, Review):
                reviews.append(modal.windowTitle())
                modal.ok.click()
            elif modal:
                modal.reject()
        QTimer.singleShot(50, accept)
        w.merge_btn.click()
        self.ready()
        self.assertFalse(w.merge_btn.isVisible())
        self.assertIn("## Local", w.editor.toPlainText())
        self.assertEqual(b"print(42)", (w.skill.root / "scripts/data.py").read_bytes())
        QTimer.singleShot(50, accept)
        w.publish_btn.click()
        self.ready()
        dest = self.layout.codex / "skills/official"
        self.assertEqual(snapshot(dest), snapshot(w.skill.root))
        QTimer.singleShot(50, accept)
        publish(w, undo=True)
        self.ready()
        self.assertFalse(dest.exists())
        self.assertTrue(self.official.exists())
        self.assertEqual(3, len(reviews))

from pathlib import Path
import shutil
from uuid import uuid4
import unittest

from skilltree.library import Layout, index_skill
from skilltree.storage import copy_to_workspace


class Sandbox(unittest.TestCase):
    def setUp(self):
        parent = (Path(__file__).resolve().parents[1] / ".run-tmp").resolve()
        self.root = parent / ("test-" + uuid4().hex)
        self.root.mkdir(parents=True)
        self.addCleanup(self.clean, parent)
        self.layout = Layout(self.root / "workspace", self.root / "home/.codex", self.root / "home")
        self.layout.workspace.mkdir()
        self.layout.codex.mkdir(parents=True)

    def clean(self, parent):
        path = self.root.resolve()
        if path.parent == parent and path.name.startswith("test-"):
            shutil.rmtree(path)

    def example(self, name="demo", folder=None):
        path = (folder or self.layout.workspace / "skills") / name
        (path / "scripts").mkdir(parents=True)
        (path / "SKILL.md").write_text(
            f"---\nname: {name}\ndescription: local sample\n---\n# A\n\n[script](scripts/data.py)\n\n"
            "## B\n\nmiddle\n\n## C\n\nlast\n", encoding="utf-8", newline="\n")
        (path / "scripts/data.py").write_bytes(b"class Foo:\n    def run(self):\n        return 2\n")
        return path

    def override(self):
        system = self.example(folder=self.layout.codex / "skills/.system")
        local = copy_to_workspace(self.layout, index_skill(system, "system"))
        return system, index_skill(local, "override")

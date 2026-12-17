import os
from pathlib import Path
import shutil
import tomllib
from unittest import skipUnless
from unittest.mock import patch

from skilltree.deploy import plan_deploy, receipt_path
from skilltree.library import Problem, index_skill, scan
from skilltree.storage import snapshot, tracked_base, changes, copy_to_workspace
from skilltree.merge import inspect_updates, prepare_merge
from .support import Sandbox


class Reconciliation(Sandbox):
    def test_fast_forward_changes_in_resources_only(self):
        system, s = self.override()
        (system / "scripts/data.py").write_bytes(b"print(42)")
        (system / "resources.bin").write_bytes(b"\x00\xff")
        catalog = scan(self.layout)
        inspect_updates(self.layout, catalog)
        self.assertEqual({"scripts/data.py", "resources.bin"}, set(catalog.find(s.root).upstream_changes))
        p = prepare_merge(self.layout, s)
        self.assertEqual({"scripts/data.py", "resources.bin"}, set(changes(p.local, p.result)))
        history = p.apply(self.layout)
        self.assertTrue(history.is_dir())
        self.assertEqual(snapshot(s.root), snapshot(system))
        self.assertEqual(snapshot(tracked_base(self.layout, "demo")), snapshot(system))
        inspect_updates(self.layout, catalog)
        self.assertFalse(catalog.find(s.root).upstream_changes)
        self.assertEqual(["override", "system"], [item.source for item in scan(self.layout).skills])

    @skipUnless(shutil.which("git"), "requires Git for auto merge")
    def test_overlapping_file_disjoint_changes(self):
        system, s = self.override()
        entry = s.root / "SKILL.md"
        entry.write_bytes(entry.read_bytes().replace(b"# A", b"# Mine"))
        origin = system / "SKILL.md"
        origin.write_bytes(origin.read_bytes().replace(b"last", b"new version"))
        plan = prepare_merge(self.layout, s)
        self.assertEqual(set(), plan.conflicts)
        plan.apply(self.layout)
        self.assertIn(b"# Mine", entry.read_bytes())
        self.assertIn(b"new version", entry.read_bytes())
        self.assertNotIn(b"# Mine", origin.read_bytes())
        self.assertEqual(snapshot(system), snapshot(tracked_base(self.layout, "demo")))

    def test_conflict_cannot_apply_and_manual_resolution(self):
        system, s = self.override()
        (system / "scripts/data.py").write_bytes(b"x=3\n")
        (s.root / "scripts/data.py").write_bytes(b"x=5\n")
        before = snapshot(s.root)
        p = prepare_merge(self.layout, s)
        self.assertEqual({"scripts/data.py"}, p.conflicts)
        with self.assertRaises(Problem):
            p.apply(self.layout)
        self.assertEqual(snapshot(s.root), before)
        p.choose("scripts/data.py", "edited", "x=8\n")
        p.apply(self.layout)
        self.assertEqual("x=8\n", (s.root / "scripts/data.py").read_text())
        self.assertEqual(prepare_merge(self.layout, s).base, snapshot(system))

    def test_delete_modify_and_binary_conflicts(self):
        system, s = self.override()
        (system / "scripts/data.py").unlink()
        (s.root / "scripts/data.py").write_bytes(b"# mine")
        (system / "a.bin").write_bytes(b"\x00new")
        (s.root / "a.bin").write_bytes(b"\x00mine")
        p = prepare_merge(self.layout, s)
        self.assertEqual({"scripts/data.py", "a.bin"}, p.conflicts)
        p.choose("scripts/data.py", "upstream")
        p.choose("a.bin", "local")
        p.apply(self.layout)
        self.assertFalse((s.root / "scripts/data.py").exists())
        self.assertEqual((s.root / "a.bin").read_bytes(), b"\x00mine")

    def test_concurrent_changes_to_source_or_upstream(self):
        system, s = self.override()
        (system / "notes").write_bytes(b"a")
        p = prepare_merge(self.layout, s)
        (system / "notes").write_bytes(b"b")
        with self.assertRaises(Problem):
            p.apply(self.layout)
        p = prepare_merge(self.layout, s)
        (s.root / "outside").write_bytes(b"c")
        with self.assertRaises(Problem):
            p.apply(self.layout)
        self.assertIn("outside", snapshot(s.root))
        self.assertNotIn("notes", snapshot(tracked_base(self.layout, s.name)))


class DeployTests(Sandbox):
    def test_create_and_deploy_new_then_undo(self):
        s = index_skill(self.example(), "local")
        p = plan_deploy(self.layout, s)
        self.assertFalse(p.config_changed)
        p.apply()
        self.assertEqual(snapshot(s.root), snapshot(p.destination))
        plan_deploy(self.layout, s, undo=True).apply()
        self.assertTrue(s.root.is_dir())
        self.assertFalse(p.destination.exists())
        self.assertFalse((self.layout.codex / "config.toml").exists())

    def test_restore_config_and_do_not_mutate_system(self):
        system, s = self.override()
        base = snapshot(system)
        cfg = self.layout.codex / "config.toml"
        old = b'# original\r\n[features]\r\nsomething = false'
        cfg.write_bytes(old)
        p = plan_deploy(self.layout, s)
        p.apply()
        rules = tomllib.loads(cfg.read_text())["skills"]["config"]
        self.assertEqual([{"enabled": False, "path": str(system / "SKILL.md")}], rules)
        self.assertTrue(cfg.read_bytes().startswith(old))
        more = b"\r\n[other]\r\nanother = 1\r\n"
        cfg.write_bytes(cfg.read_bytes()+more)
        (s.root / "readme.txt").write_text("added")
        plan_deploy(self.layout, s).apply()
        self.assertEqual(1, cfg.read_bytes().count(b"[[skills.config]]"))
        plan_deploy(self.layout, s, undo=True).apply()
        self.assertEqual(old + more, cfg.read_bytes())
        self.assertFalse(p.destination.exists())
        self.assertEqual(base, snapshot(system))

    def test_user_disabled_original_preserved(self):
        system, s = self.override()
        data = f"[[skills.config]]\npath = '{system / 'SKILL.md'}'\nenabled = false\n".encode()
        cfg = self.layout.codex / "config.toml"
        cfg.write_bytes(data)
        p = plan_deploy(self.layout, s)
        self.assertFalse(p.config_changed)
        p.apply()
        plan_deploy(self.layout, s, undo=True).apply()
        self.assertEqual(data, cfg.read_bytes())

    def test_rollback_after_config_error(self):
        _, s = self.override()
        p = plan_deploy(self.layout, s)
        with patch("skilltree.deploy.atomic_write", side_effect=PermissionError("test")):
            with self.assertRaises(PermissionError):
                p.apply()
        self.assertFalse(p.destination.exists())
        self.assertFalse(receipt_path(self.layout, "demo").exists())

    def test_reject_stale_config_and_target(self):
        _, s = self.override()
        cfg = self.layout.codex / "config.toml"
        p = plan_deploy(self.layout, s)
        cfg.write_text("# external")
        with self.assertRaises(Problem):
            p.apply()
        self.assertFalse(p.destination.exists())
        self.assertEqual("# external", cfg.read_text())
        plan_deploy(self.layout, s).apply()
        (p.destination / "extra").write_bytes(b"outside")
        for undo in (True, False):
            with self.assertRaises(Problem):
                plan_deploy(self.layout, s, undo=undo)
        self.assertTrue((p.destination / "extra").exists())

    def test_reject_unmanaged_or_duplicate_skill(self):
        s = index_skill(self.example(), "local")
        user = self.example(folder=self.layout.codex / "skills")
        with self.assertRaises(Problem):
            plan_deploy(self.layout, s)
        self.assertTrue(user.exists())

    def test_config_conflict_duplicate_name_and_stale_base(self):
        system, s = self.override()
        cfg = self.layout.codex / "config.toml"
        for value in ['[[skills.config]]\nname="demo"\nenabled=false', "[broken", "[skills]\nconfig=[]"]:
            cfg.write_text(value)
            with self.assertRaises(Problem):
                plan_deploy(self.layout, s)
        cfg.unlink()
        (system / "added").write_bytes(b"x")
        with self.assertRaises(Problem):
            plan_deploy(self.layout, s)

    def test_user_config_block_not_overwritten(self):
        _, s = self.override()
        cfg = self.layout.codex / "config.toml"
        plan_deploy(self.layout, s).apply()
        cfg.write_bytes(cfg.read_bytes().replace(b"enabled = false", b"enabled = true"))
        with self.assertRaises(Problem):
            plan_deploy(self.layout, s, undo=True)
        self.assertIn(b"enabled = true", cfg.read_bytes())

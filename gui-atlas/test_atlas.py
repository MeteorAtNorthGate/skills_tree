"""Offline checks for topic routing, palette math, deployment and reversal."""
from contextlib import redirect_stdout
import importlib.util
import io
import json
from pathlib import Path
import re
import shutil
import unittest
from unittest.mock import patch
from install import ROOT, packages, process, guidance_plan, update_guidance
from common import experiment_style
from skilltree.deploy import plan_deploy, receipt_path
from tests.support import Sandbox
from skilltree.library import Problem, index_skill
from skilltree.storage import snapshot, validate
import run


def load_palette():
    path=ROOT/"skills/gui-design/scripts/palette.py"
    spec=importlib.util.spec_from_file_location("palette",path)
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Atlas(Sandbox):
    def copy_skills(self):
        for name in packages(ROOT):
            shutil.copytree(ROOT/"skills"/name,self.layout.workspace/"skills"/name,ignore=shutil.ignore_patterns("__pycache__"))

    def test_index(self):
        names=packages(ROOT)
        self.assertEqual(len(names),21)
        self.assertEqual(names[0],"gui-design")
        self.assertEqual(set(names[1:]),{f.name for f in (ROOT/"skills").glob("style-*") if f.is_dir()})
        for name in names:
            folder=ROOT/"skills"/name
            if name.startswith("style-"):
                self.assertFalse((ROOT/"skills"/("gui-"+name.removeprefix("style-"))).exists())
                self.assertEqual((folder/"agents/openai.yaml").read_text("utf8").strip(),
                                 "policy:\n  allow_implicit_invocation: false")
                self.assertIn("../gui-design/SKILL.md",(folder/"SKILL.md").read_text("utf8"))
            validate(snapshot(folder,clean=True),name)
            self.assertEqual(index_skill(folder,"local").issues(),[],name)
            for file in folder.rglob("*.md"):
                for rel in re.findall(r"(?:\]\(|`)([./][^\s`)]*/SKILL\.md)(?:\)|`)",file.read_text(encoding="utf8")):
                    self.assertTrue((file.parent/rel).is_file(),rel)

    def test_experiment_names(self):
        for name in ("style-glass","gui-glass"):
            self.assertEqual(experiment_style({"case":"glass","skills":{"gui-design":"a",name:"b"}}),name)
        with self.assertRaises(ValueError):
            experiment_style({"case":"glass","skills":{"gui-design":"a","style-flat":"b"}})

    def test_prepare_new_experiment(self):
        labs=self.root/"labs"
        with patch.object(run,"LABS",labs):
            run.prepare("trial","glass")
        lab=labs/"trial/glass"
        record=json.loads((lab/"manifest.json").read_text("utf8"))
        self.assertEqual(experiment_style(record),"style-glass")
        self.assertEqual(set(record["skills"]),{p.name for p in (lab/"app/.agents/skills").iterdir()})
        guide=(lab/"app/AGENTS.md").read_text("utf8")
        self.assertLess(guide.index("gui-design/SKILL.md"),guide.index("style-glass/SKILL.md"))
        for name in record["skills"]:
            self.assertEqual(snapshot(lab/"app/.agents/skills"/name),snapshot(ROOT/"skills"/name,clean=True))

    def test_global_guidance(self):
        path=self.layout.codex/"AGENTS.md"
        self.assertFalse(path.exists())
        update_guidance(*guidance_plan(self.layout))
        block=path.read_bytes()
        self.assertIn(b"gui-design",block)
        self.assertIn(b"style-*",block)
        update_guidance(*guidance_plan(self.layout,undo=True))
        self.assertFalse(path.exists())
        for original in (b"",b"\xef\xbb\xbf# Keep\r\nText.",b"# User\n"):
            path.write_bytes(original)
            update_guidance(*guidance_plan(self.layout))
            injected=path.read_bytes()
            self.assertTrue(injected.startswith(original))
            path.write_bytes(injected+b"\r\n# Later")
            update_guidance(*guidance_plan(self.layout))
            self.assertEqual(path.read_bytes(),injected+b"\r\n# Later")
            update_guidance(*guidance_plan(self.layout,undo=True))
            self.assertEqual(path.read_bytes(),original+b"\r\n# Later")
        path.write_bytes(block.replace(b"gui-design",b"edited"))
        for undo in (False,True):
            with self.assertRaises(Problem):
                guidance_plan(self.layout,undo)

    def test_legacy_migration(self):
        layout=self.layout
        self.copy_skills()
        legacy=self.example("gui-glass")
        plan_deploy(layout,index_skill(legacy,"local")).apply()
        legacy.rename(self.root/"old-source")
        original=layout.codex/"skills/gui-glass/SKILL.md"
        new=layout.codex/"skills/style-glass"
        manual=layout.codex/"skills/gui-flat/SKILL.md"
        manual.parent.mkdir()
        manual.write_bytes(b"unmanaged")
        saved=original.read_bytes()
        with redirect_stdout(io.StringIO()):
            original.write_bytes(saved+b"\nEdited")
            with self.assertRaises(Problem):
                process(layout,"apply")
            self.assertFalse(new.exists())
            self.assertFalse((layout.codex/"AGENTS.md").exists())
            original.write_bytes(saved)
            process(layout,"preview")
            self.assertTrue(original.exists())
            process(layout,"apply")
            self.assertFalse(original.parent.exists())
            self.assertFalse(receipt_path(layout,"gui-glass").exists())
            self.assertTrue(receipt_path(layout,"style-glass").exists())
            self.assertEqual(snapshot(new),snapshot(layout.workspace/"skills/style-glass"))
            self.assertEqual(manual.read_bytes(),b"unmanaged")
            self.assertTrue(list((layout.state/"history/gui-glass").glob("*/0-skills/SKILL.md")))
            process(layout,"undo")
            self.assertFalse(new.exists())
            self.assertEqual(manual.read_bytes(),b"unmanaged")

    def test_palette(self):
        p=load_palette()
        black,white=p.rgb("000000"),p.rgb("#ffffff")
        self.assertEqual(p.check(black,white)["ratio"],21)
        self.assertEqual(p.check(white,white)["ratio"],1)
        self.assertFalse(p.check(p.rgb("777777"),white)["at_least_4.5"])
        self.assertTrue(p.check(p.rgb("767676"),white)["at_least_4.5"])
        self.assertEqual(p.wheel(p.rgb("ff0000"))["opposite"],"#00ffff")
        self.assertIn("neutral",p.wheel(white))

    def test_deployment(self):
        with redirect_stdout(io.StringIO()):
            layout=self.layout
            self.copy_skills()
            cache=layout.codex/"plugins/cache/openai-curated-remote"
            for plugin in ["sites","visualize","sites-remix"]:
                path=cache/plugin/"1.0/skills"/plugin/"SKILL.md"
                path.parent.mkdir(parents=True)
                path.write_text(f"---\nname: {plugin}\ndescription: Sample\n---\n# Test\n",encoding="utf8")
            original=snapshot(cache)
            cfg=layout.codex/"config.toml"
            before=b'# Keep\r\n[[skills.config]]\r\nname = "unrelated"\r\nenabled = false\r\n'
            cfg.write_bytes(before)
            process(layout,"preview")
            self.assertEqual(cfg.read_bytes(),before)
            process(layout,"apply")
            self.assertEqual(len(list((layout.codex/"skills").glob("gui-*/SKILL.md"))),1)
            self.assertEqual(len(list((layout.codex/"skills").glob("style-*/SKILL.md"))),20)
            guidance=layout.codex/"AGENTS.md"
            self.assertEqual(guidance.read_bytes().count(b"gui-design"),1)
            after=cfg.read_bytes()
            self.assertTrue(after.startswith(before))
            self.assertEqual(after.count(b"enabled = false"),3)
            self.assertNotIn(b"sites-remix",after)
            process(layout,"apply")
            self.assertEqual(cfg.read_bytes(),after)
            external=layout.codex/"skills/style-flat/SKILL.md"
            baseline=external.read_bytes()
            external.write_bytes(baseline+b"\n# External edit")
            with self.assertRaises(Problem):
                process(layout,"undo")
            self.assertEqual(cfg.read_bytes(),after)
            external.write_bytes(baseline)
            newer=b'\r\n# user added this later\r\n'
            cfg.write_bytes(after+newer)
            process(layout,"undo")
            self.assertEqual(snapshot(cache),original)
            self.assertEqual(cfg.read_bytes(),before+newer)
            self.assertFalse(list((layout.codex/"skills").glob("gui-*")))
            self.assertFalse(list((layout.codex/"skills").glob("style-*")))
            self.assertFalse(guidance.exists())


if __name__=="__main__":
    unittest.main()

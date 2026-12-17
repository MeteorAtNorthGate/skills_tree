"""Opt-in integration with real local binaries, isolated from the user's CODEX_HOME."""

from pathlib import Path
import json
import os
import queue
import threading
import subprocess
import unittest

from skilltree.library import index_skill
from skilltree.storage import copy_to_workspace, snapshot, changes
from skilltree.deploy import plan_deploy
from skilltree.merge import prepare_merge
from .support import Sandbox


def list_skills(exe, layout):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("CODEX_", "OPENAI_", "CHATGPT_"))}
    env.update(CODEX_HOME=str(layout.codex), HOME=str(layout.user), USERPROFILE=str(layout.user))
    with subprocess.Popen([str(exe), "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, cwd=layout.workspace, env=env,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as proc:
        responses = queue.Queue()

        def read():
            for line in proc.stdout:
                responses.put(json.loads(line))
            responses.put(None)

        reader = threading.Thread(target=read, daemon=True)
        reader.start()

        def request(method, params, req_id=None):
            message = dict(method=method, params=params)
            if req_id:
                message["id"] = req_id
            proc.stdin.write((json.dumps(message) + "\n").encode())
            proc.stdin.flush()
            while req_id:
                response = responses.get(timeout=12)
                if response is None or response.get("error"):
                    raise RuntimeError(f"Unexpected app-server response: {response}")
                if response.get("id") == req_id:
                    return response["result"]

        try:
            request("initialize", {"clientInfo": {"name": "skilltree_test", "title": "SkillTree",
                                                   "version": "0.1.0"}}, 1)
            request("initialized", {})
            info = request("skills/list", {"cwds": [str(layout.workspace)], "forceReload": True}, 2)
            return [s for s in info["data"][0]["skills"] if s["name"] == "skill-creator"]
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            reader.join(timeout=2)


@unittest.skipUnless(os.getenv("SKILLTREE_TEST_CODEX"), "Set SKILLTREE_TEST_CODEX to executable paths")
class RealClients(Sandbox):
    def test_bundled_override_update_and_undo(self):
        bins = [Path(v).resolve(strict=True) for v in os.environ["SKILLTREE_TEST_CODEX"].split(os.pathsep)]
        layout = self.layout
        first = list_skills(bins[0], layout)
        self.assertIn(("system", True), [(r["scope"], r["enabled"]) for r in first])
        system = layout.codex / "skills/.system/skill-creator"
        original = snapshot(system)
        dest = copy_to_workspace(layout, index_skill(system, "system"))
        with (dest / "SKILL.md").open("ab") as f:
            f.write(b"\n\n## Test customization\n")
        skill = index_skill(dest, "override")
        p = plan_deploy(layout, skill)
        p.apply()
        for exe in bins:
            info = list_skills(exe, layout)
            actual = {(r["scope"], r["enabled"]) for r in info}
            self.assertEqual({("system", False), ("user", True)}, actual)
            active = next(r for r in info if r["enabled"])
            self.assertEqual(Path(active["path"]), p.destination / "SKILL.md")
            plan = prepare_merge(layout, skill)
            print(exe.name, sorted(actual), "upstream", changes(plan.base, plan.upstream))
            if plan.base != plan.upstream:
                self.assertFalse(plan.conflicts)
                plan.apply(layout)
                plan_deploy(layout, skill).apply()
            self.assertIn(b"Test customization", (p.destination / "SKILL.md").read_bytes())
            self.assertEqual(snapshot(p.destination), snapshot(dest))
            self.assertEqual(snapshot(system), plan.upstream)
        plan_deploy(layout, skill, undo=True).apply()
        restored = list_skills(bins[0], layout)
        self.assertEqual([("system", True)], [(r["scope"], r["enabled"]) for r in restored])
        self.assertEqual(snapshot(system), original)

"""Reconcile the original bundled copy, the workspace copy and today's bundled copy."""

from dataclasses import dataclass, field
from uuid import uuid4
import subprocess

from .library import Problem, under, valid_name
from .storage import (snapshot, tracked_base, transaction, Change, Tree, validate,
                      remove_temp, changes)


def as_text(raw):
    if raw is None or b"\x00" in raw:
        return None
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None


def merge_text(scratch, base, local, upstream):
    if any(as_text(raw) is None for raw in (base, local, upstream)):
        return None
    temp = scratch / (".skilltree-tmp-" + uuid4().hex)
    temp.mkdir(parents=True)
    try:
        for name, raw in [("base", base), ("local", local), ("upstream", upstream)]:
            (temp / name).write_bytes(raw)
        try:
            proc = subprocess.run(
                ["git", "merge-file", "-p", "--diff3", "-L", "local", "-L", "base", "-L", "upstream",
                 "local", "base", "upstream"],
                cwd=temp, capture_output=True, timeout=10,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.TimeoutExpired):
            return None
        if proc.returncode == 0:
            return proc.stdout
        return None
    finally:
        remove_temp(temp, scratch)


@dataclass
class MergePlan:
    name: str
    base: Tree
    local: Tree
    upstream: Tree
    result: Tree = field(default_factory=dict)
    conflicts: set[str] = field(default_factory=set)
    reasons: dict[str, str] = field(default_factory=dict)

    def analyze(self, scratch):
        for path in sorted(self.base.keys() | self.local.keys() | self.upstream.keys()):
            b, l, u = self.base.get(path), self.local.get(path), self.upstream.get(path)
            if l == u or u == b:
                chosen = l
            elif l == b:
                chosen = u
                self.reasons[path] = "跟随上游"
            else:
                chosen = merge_text(scratch, b, l, u)
                if chosen is None:
                    self.conflicts.add(path)
                    self.reasons[path] = "待解决"
                    chosen = l
                else:
                    self.reasons[path] = "自动合并"
            if chosen is not None:
                self.result[path] = chosen
        return self

    def choose(self, path, option, text=None):
        if option == "edited":
            if text is None:
                raise Problem("缺少编辑内容。")
            data = text.encode("utf-8")
        elif option == "local":
            data = self.local.get(path)
        elif option == "upstream":
            data = self.upstream.get(path)
        else:
            raise Problem("无效的冲突处理选项。")
        if data is None:
            self.result.pop(path, None)
        else:
            self.result[path] = data
        self.reasons[path] = {"local":"保留本地", "upstream":"使用上游", "edited":"手动编辑"}[option]
        self.conflicts.discard(path)

    def apply(self, layout):
        if self.conflicts:
            raise Problem("仍有未解决的冲突。")
        validate(self.result, self.name)
        upstream = system_path(layout, self.name)
        if snapshot(upstream, clean=True) != self.upstream:
            raise Problem("Codex 内置技能在预览后又发生了变化，请重新合并。")
        edits = [
            Change(layout.workspace / "overrides" / self.name, self.local, self.result),
            Change(tracked_base(layout, self.name), self.base, self.upstream),
        ]
        return transaction(layout, self.name, edits)


def system_path(layout, name):
    return under(layout.codex, f"skills/.system/{name}")


def inspect_updates(layout, catalog):
    """Check the entire upstream package, including resources, on every rescan."""
    for skill in catalog.skills:
        if skill.source != "override":
            continue
        name = skill.root.name
        skill.upstream_changes.clear()
        try:
            valid_name(name)
            base = snapshot(tracked_base(layout, name))
            upstream = snapshot(system_path(layout, name), clean=True)
            if not base:
                skill.upstream_note = "缺少上次的基线"
            elif not upstream:
                skill.upstream_note = "当前内置目录没有这个技能"
            else:
                skill.upstream_changes = changes(base, upstream)
                skill.upstream_note = ("上游已有更新" if skill.upstream_changes else "上游未变")
        except (Problem, OSError, RuntimeError) as exc:
            skill.upstream_note = str(exc)


def prepare_merge(layout, skill):
    name = skill.root.name
    valid_name(name)
    if skill.source != "override" or skill.root != layout.workspace / "overrides" / name:
        raise Problem("请选择从 Codex 内置技能复制的定制版本。")
    base = snapshot(tracked_base(layout, name))
    if not base:
        raise Problem("找不到上次保存的官方基线，无法安全合并。")
    upstream = snapshot(system_path(layout, name), clean=True)
    if not upstream:
        raise Problem("当前 Codex 未提供这个内置技能。已保留定制版本。")
    local = snapshot(skill.root)
    if not local:
        raise Problem("本地副本不存在，请重新扫描。")
    validate(upstream, name)
    scratch = under(layout.workspace, ".skilltree/tmp")
    return MergePlan(name, base, local, upstream).analyze(scratch)

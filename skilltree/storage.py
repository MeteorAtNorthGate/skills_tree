"""Full directory snapshots and checked replacement of local packages."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import shutil
from uuid import uuid4

from .library import IGNORE, Problem, linked, under, valid_name
from .outline import parse

Tree = dict[str, bytes]
MAX_PACKAGE = 128 * 1024 * 1024


def snapshot(path: Path, *, clean=False) -> Tree | None:
    """None means absent, {} means an existing empty directory."""
    if linked(path):
        raise Problem(f"技能根目录是链接，已停止 · {path}")
    if not path.exists():
        return None
    if not path.is_dir():
        raise Problem(f"目标应当是目录 · {path}")
    files = {}
    pending = [path]
    size = 0
    while pending:
        folder = pending.pop()
        for item in folder.iterdir():
            if clean and (item.name in IGNORE or item.name.endswith((".pyc", ".pyo"))):
                continue
            if linked(item):
                raise Problem(f"技能包含符号链接或目录联接，请先检查 · {item}")
            if item.name in (".git", ".skilltree"):
                raise Problem(f"此技能包含独立的工作区，不能整体替换 · {item}")
            if item.is_dir():
                pending.append(item)
            elif item.is_file():
                size += item.stat().st_size
                if size > MAX_PACKAGE:
                    raise Problem("技能超过 128 MiB，请先移出大型资源。")
                files[item.relative_to(path).as_posix()] = item.read_bytes()
            else:
                raise Problem(f"非常规文件 · {item}")
    return files


def digest(tree):
    if tree is None:
        return None
    h = hashlib.sha256()
    for rel, data in sorted(tree.items()):
        h.update(rel.encode("utf-8") + b"\0" + hashlib.sha256(data).digest())
    return h.hexdigest()


def changes(before, after):
    a, b = before or {}, after or {}
    return {p: "新增" if p not in a else "删除" if p not in b else "修改"
            for p in sorted(a.keys() | b.keys()) if a.get(p) != b.get(p)}


def validate(tree, name):
    valid_name(name)
    if not tree or not tree.get("SKILL.md"):
        raise Problem("缺少有效的 SKILL.md 入口。")
    try:
        body = tree["SKILL.md"].decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise Problem("请把 SKILL.md 保存为 UTF-8。") from exc
    outline = parse("SKILL.md", body)
    if outline.errors:
        raise Problem("入口文件 · " + outline.errors[0][1])
    if outline.meta["name"] != name:
        raise Problem(f"请让 SKILL.md 的 name 与技能目录名 {name} 一致。")
    for rel, data in tree.items():
        if b"<<<<<<< " in data and b"=======" in data and b">>>>>>> " in data:
            raise Problem(f"请先解决冲突标记 · {rel}")


def write_tree(path, tree):
    path.mkdir(parents=True, exist_ok=False)
    for rel, data in tree.items():
        target = under(path, rel)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as fh:
            fh.write(data)


def remove_temp(path, parent):
    if (path.name.startswith(".skilltree-tmp-") and not linked(path)
            and path.resolve().parent == parent.resolve() and path.exists()):
        shutil.rmtree(path)


@dataclass
class Change:
    path: Path
    before: Tree | None
    after: Tree | None


def transaction(layout, name, edits: list[Change], finalize=None):
    """Stage on each target volume and keep previous snapshots for recovery.

    The config edit, if needed, is a single compare-and-replace performed last.
    All swapped directories are restored on exceptions before commit.
    """
    valid_name(name)
    operation = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid4().hex[:10]
    history = under(layout.workspace, f".skilltree/history/{name}/{operation}")
    allowed = {layout.workspace / "overrides" / name, layout.workspace / "skills" / name,
               layout.codex / "skills" / name, layout.state / "upstream" / name,
               layout.state / "installed" / name}
    staged, applied, cleanup = [], [], []
    try:
        for i, change in enumerate(edits):
            dest = change.path
            if dest not in allowed:
                raise Problem(f"目标不属于此技能 · {dest}")
            root = layout.codex if dest == layout.codex / "skills" / name else layout.workspace
            under(root, dest.relative_to(root).as_posix())
            if snapshot(dest) != change.before:
                raise Problem(f"预览后目录内容发生变化，请重新检查 · {dest}")
            if change.before == change.after:
                continue
            if change.before is not None:
                write_tree(history / f"{i}-{dest.parent.name}", change.before)
            dest.parent.mkdir(parents=True, exist_ok=True)
            stage = dest.with_name(".skilltree-tmp-new-" + uuid4().hex)
            old = dest.with_name(".skilltree-tmp-old-" + uuid4().hex)
            if change.after is not None:
                cleanup.append(stage)
                write_tree(stage, change.after)
                if snapshot(stage) != change.after:
                    raise Problem(f"写入校验未通过 · {dest.name}")
            staged.append((change, old, stage))
        for change, old, stage in staged:
            dest = change.path
            if snapshot(dest) != change.before:
                raise Problem(f"目录已被其他程序更新 · {dest}")
            if change.before is not None:
                dest.rename(old)
            applied.append((change, old, stage))
            if change.after is not None:
                stage.rename(dest)
        if finalize:
            finalize()
    except Exception:
        for change, old, stage in reversed(applied):
            if change.path.exists():
                if snapshot(change.path) != change.after:
                    raise Problem(f"发生并发写入，已保留现场。备份目录 · {history}")
                change.path.rename(stage)
                if stage not in cleanup:
                    cleanup.append(stage)
            if old.exists():
                old.rename(change.path)
        raise
    else:
        cleanup.extend(old for _, old, _ in applied)
    finally:
        for path in cleanup:
            try:
                remove_temp(path, path.parent)
            except OSError:
                # A scanner can still hold a handle. Never delete an unrelated path.
                pass
    return history if history.exists() else None


def tracked_base(layout, name):
    return under(layout.workspace, f".skilltree/upstream/{name}")


def copy_to_workspace(layout, skill):
    name = skill.name
    valid_name(name)
    system = skill.source == "system"
    dest = under(layout.workspace, ("overrides/" if system else "skills/") + name)
    if not layout.writable(dest) or dest.exists():
        raise Problem(f"该工作区已有同名目录或目标不可写 · {dest}")
    origin = snapshot(skill.root, clean=True)
    if not origin or "SKILL.md" not in origin:
        raise Problem("源技能不存在，请重新扫描。")
    edits = [Change(dest, None, origin)]
    if system:
        validate(origin, name)
        if skill.root != layout.codex / "skills" / ".system" / name:
            raise Problem("此内置技能的目录与名称不一致，无法跟踪上游。")
        edits.append(Change(tracked_base(layout, name), None, origin))
    transaction(layout, name, edits)
    return dest

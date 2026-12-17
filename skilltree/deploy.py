"""User-scope deployment. Never write to .system or to the plugin cache."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
import re
import tomllib
from uuid import uuid4

from .library import Problem, under, atomic_write, valid_name
from .storage import snapshot, Tree, transaction, Change, validate, digest, tracked_base
from .merge import system_path


def _read(path):
    return path.read_bytes() if path.exists() else None


def _config(data):
    try:
        settings = tomllib.loads((data or b"").decode("utf-8-sig"))
    except (UnicodeError, tomllib.TOMLDecodeError) as exc:
        raise Problem(f"不能安全读取 config.toml · {exc}") from exc
    section = settings.get("skills", {})
    if not isinstance(section, dict):
        raise Problem("config.toml 中的 skills 不是一张表。")
    rules = section.get("config", [])
    if not isinstance(rules, list) or not all(isinstance(rule, dict) for rule in rules):
        raise Problem("请先检查 config.toml 中的 skills.config 格式。")
    return rules


def _enabled(rules, name, path):
    enabled = True
    for rule in rules:
        value = rule.get("path")
        if rule.get("name") == name or (isinstance(value, str) and Path(value) == path):
            enabled = rule.get("enabled", True)
    return enabled


def _block(name, system, identifier, newline):
    """Reconstruct the exact text owned by this app, never a substring from a manifest."""
    if not re.fullmatch(r"[0-9a-f]{32}", identifier):
        raise Problem("部署记录损坏，无法核对配置标记。")
    path = json.dumps(str(system / "SKILL.md"), ensure_ascii=False)
    lines = ["", "", f"# SkillTree {name} {identifier}", "[[skills.config]]",
             "path = " + path, "enabled = false", f"# End SkillTree {identifier}", ""]
    return newline.join(lines).encode("utf-8")


def receipt_path(layout, name):
    return under(layout.workspace, f".skilltree/installed/{name}")


@dataclass
class Deployment:
    layout: object
    source: Path
    name: str
    destination: Path
    before: Tree | None
    after: Tree | None
    old_config: bytes | None
    new_config: bytes | None
    old_record: Tree | None
    new_record: Tree | None
    override: bool
    baseline: str | None

    @property
    def config_changed(self):
        return self.old_config != self.new_config

    def apply(self):
        config = under(self.layout.codex, "config.toml")
        if self.after is not None:
            if snapshot(self.source, clean=True) != self.after:
                raise Problem("工作区在预览后发生变化，请重新注入。")
            if self.override and digest(snapshot(system_path(self.layout, self.name), clean=True)) != self.baseline:
                raise Problem("上游已变化，请重新检查。")
        edits = [
            Change(self.destination, self.before, self.after),
            Change(receipt_path(self.layout, self.name), self.old_record, self.new_record),
        ]

        def update_config():
            if _read(config) != self.old_config:
                raise Problem("配置已由其他程序更新，本次操作已取消。")
            if self.config_changed:
                if self.new_config is None:
                    config.unlink()
                else:
                    atomic_write(config, self.new_config, self.old_config)
        return transaction(self.layout, self.name, edits, update_config)


def plan_deploy(layout, skill, *, undo=False):
    name = skill.root.name
    valid_name(name)
    if not skill.editable or not layout.writable(skill.root):
        raise Problem("请先复制到工作区。")
    dest = under(layout.codex, f"skills/{name}")
    if dest.resolve() == skill.root.resolve() or dest.resolve() in skill.root.resolve().parents:
        raise Problem("技能源目录与注入目录重叠。")
    original = snapshot(dest)
    old_record = snapshot(receipt_path(layout, name))
    cfg = under(layout.codex, "config.toml")
    old_config = _read(cfg)
    new_config = old_config
    rules = _config(old_config)
    system = system_path(layout, name)
    override = skill.source == "override"
    meta = {"path": str(dest), "source": str(skill.root), "rule": "", "override": override,
            "created_config": old_config is None, "crlf": b"\r\n" in (old_config or b"")}
    if old_record is not None:
        try:
            record = json.loads(old_record["receipt.json"])
            if (not isinstance(record, dict) or any(record[k] != meta[k] for k in ("path", "source", "override"))
                    or not isinstance(record["rule"], str)):
                raise Problem("部署记录与当前目录不匹配。")
            meta.update({k: record[k] for k in ("rule", "crlf", "created_config")})
            if original is None or record["digest"] != digest(original):
                raise Problem("目标已在 SkillTree 之外修改，已停止覆盖。请先对比工作区与个人目录。")
        except (ValueError, KeyError, TypeError, UnicodeError) as exc:
            raise Problem("无法验证部署记录。") from exc
    elif original is not None:
        raise Problem(f"个人技能目录已存在，SkillTree 不会接管它。\n{dest}")
    elif undo:
        raise Problem("这里没有可撤回的部署记录。")
    nl = "\r\n" if meta["crlf"] else "\n"
    owned = _block(name, system, meta["rule"], nl) if meta["rule"] else b""
    if owned and (old_config or b"").count(owned) != 1:
        raise Problem("之前写入的配置段已被改动，请先检查 config.toml。")
    base_digest = None
    if undo:
        if owned:
            new_config = old_config.replace(owned, b"", 1)
            _config(new_config)
            if not new_config and meta["created_config"]:
                new_config = None
        new_record = candidate = None
    else:
        candidate = snapshot(skill.root, clean=True)
        validate(candidate, name)
        if not _enabled(rules, name, dest / "SKILL.md"):
            raise Problem("现有配置已禁用目标技能，请先检查同名或同路径的禁用规则。")
        if override:
            baseline = snapshot(tracked_base(layout, name))
            if not baseline or baseline != snapshot(system, clean=True):
                raise Problem("上游与基线不一致，请先执行「合并官方更新」。")
            base_digest = digest(baseline)
            if _enabled(rules, name, system / "SKILL.md"):
                if owned:
                    raise Problem("有更晚的配置重新启用了内置版本，请先检查 config.toml。")
                meta["rule"] = uuid4().hex
                new_config = (old_config or b"") + _block(name, system, meta["rule"], nl)
                new_rules = _config(new_config)
                if _enabled(new_rules, name, system / "SKILL.md"):
                    raise Problem("无法只禁用官方版本，已取消。")
        elif system.exists():
            raise Problem("检测到同名内置技能。请从内置技能创建定制版本，或给新技能换名。")
        for path in (layout.user / ".agents" / "skills" / name, layout.workspace / ".agents" / "skills" / name):
            if path.exists() and path.resolve() != dest.resolve():
                raise Problem(f"检测到同名技能，请先处理重复项。\n{path}")
        meta["digest"] = digest(candidate)
        new_record = {"receipt.json": json.dumps(meta, ensure_ascii=False, indent=2).encode()}
    return Deployment(layout, skill.root, name, dest, original, candidate,
                      old_config, new_config, old_record, new_record, override, base_digest)

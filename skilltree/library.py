"""Discovery, file handling, and local reference resolution without a Qt dependency."""

from __future__ import annotations

import codecs
import os
import posixpath
import re
import stat
import sys
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from uuid import uuid4

from .outline import Outline, parse, walk

MAX_TEXT = 1024 * 1024
IGNORE = {".venv", ".git", ".hg", ".svn", ".idea", "node_modules", "__pycache__",
          ".pytest_cache", ".run-tmp", ".skilltree", ".mypy_cache", ".ruff_cache"}
BINARY = {".pdf", ".zip", ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".ico", ".gif",
          ".docx", ".xlsx", ".pptx", ".woff", ".woff2", ".ttf", ".exe", ".dll", ".pyc"}
SOURCES = {
    "local": "工作区", "override": "定制版本", "project": "项目技能",
    "system": "Codex 内置", "user": "个人技能", "plugin": "插件缓存",
}
VALID_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


class Problem(Exception):
    """A recoverable error that can be shown directly to the editor user."""


def linked(path: Path):
    return path.is_symlink() or (getattr(path, "is_junction", lambda: False)())


def under(root: Path, rel: str) -> Path:
    """Reject traversal, drive names, NTFS streams and links, including new files."""
    parts = rel.replace("\\", "/").split("/")
    if any(not part or part in (".", "..") or part.endswith((" ", "."))
           or re.search(r'[<>:"|?*\x00-\x1f]', part)
           or re.fullmatch(r"(?:con|prn|aux|nul|com\d|lpt\d)(?:\..*)?", part, re.I)
           for part in parts):
        raise Problem(f"无效相对路径 · {rel}")
    at = root
    if linked(at):
        raise Problem(f"禁止写入链接目录 · {root}")
    for part in parts:
        at = at / part
        if linked(at):
            raise Problem(f"路径包含链接 · {at}")
    if not at.resolve().is_relative_to(root.resolve()):
        raise Problem(f"路径超出目录 · {rel}")
    return at


def valid_name(name: str):
    if len(name) > 64 or not VALID_NAME.fullmatch(name):
        raise Problem("名称请用小写英文、数字和单个短横线，长度 1–64，不以短横线开头或结尾。")
    if re.fullmatch(r"(?:con|prn|aux|nul|com\d|lpt\d)", name, re.I):
        raise Problem("这个名称是 Windows 保留设备名。")


def atomic_write(path: Path, data: bytes, before: bytes | None):
    """Optimistic update. None means the destination must be new."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(".skilltree-" + uuid4().hex + ".tmp")
    try:
        with tmp.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if before is None:
            if os.name == "nt":
                tmp.rename(path)
            else:
                os.link(tmp, path)
        else:
            if linked(path) or not path.is_file() or path.read_bytes() != before:
                raise Problem(f"磁盘上的 {path.name} 已改变，保存已暂停。请复制当前修改后重新扫描。")
            if os.name != "nt":
                tmp.chmod(stat.S_IMODE(path.stat().st_mode))
            os.replace(tmp, path)
    except FileExistsError as exc:
        raise Problem(f"该文件已存在 · {path.name}") from exc
    finally:
        tmp.unlink(missing_ok=True)


@dataclass
class TextFile:
    raw: bytes
    text: str
    newline: str
    encoding: str

    def encode(self, text):
        bom = {"utf-16-le": codecs.BOM_UTF16_LE, "utf-16-be": codecs.BOM_UTF16_BE}
        return bom.get(self.encoding, b"") + text.replace("\n", self.newline).encode(self.encoding)

    @classmethod
    def load(cls, path: Path):
        if path.suffix.lower() in BINARY:
            raise Problem("二进制资源")
        if path.stat().st_size > MAX_TEXT:
            raise Problem("文件超过 1 MiB，未加载到编辑器")
        raw = path.read_bytes()
        enc = "utf-8-sig" if raw.startswith(codecs.BOM_UTF8) else "utf-8"
        if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
            enc = "utf-16-le" if raw.startswith(codecs.BOM_UTF16_LE) else "utf-16-be"
        try:
            text = raw[2:].decode(enc) if enc.startswith("utf-16") else raw.decode(enc)
        except UnicodeDecodeError as exc:
            raise Problem("二进制或不支持的编码") from exc
        if "\x00" in text:
            raise Problem("二进制资源")
        newline = "\r\n" if "\r\n" in text else "\r" if "\r" in text else "\n"
        return cls(raw, text.replace("\r\n", "\n").replace("\r", "\n"), newline, enc)


@dataclass(frozen=True)
class Layout:
    workspace: Path
    codex: Path
    user: Path

    @classmethod
    def default(cls, workspace=None):
        home = Path.home()
        root = Path(workspace or Path(__file__).resolve().parents[1]).resolve()
        return cls(root, Path(os.getenv("CODEX_HOME") or home / ".codex").expanduser().resolve(), home)

    @property
    def state(self):
        return self.workspace / ".skilltree"

    def roots(self):
        return [
            ("system", self.codex / "skills" / ".system"),
            ("user", self.codex / "skills"),
            ("user", self.user / ".agents" / "skills"),
            ("plugin", self.codex / "plugins" / "cache"),
            ("project", self.workspace / ".agents" / "skills"),
            ("override", self.workspace / "overrides"),
            ("local", self.workspace),
        ]

    def writable(self, path):
        resolved = path.resolve()
        if not resolved.is_relative_to(self.workspace.resolve()):
            return False
        return not any(resolved.is_relative_to(root.resolve())
                       for kind, root in self.roots() if kind not in ("override", "local"))


@dataclass
class Skill:
    root: Path
    source: str
    files: dict[str, Outline] = field(default_factory=dict)
    notices: dict[str, str] = field(default_factory=dict)
    skipped: list[str] = field(default_factory=list)
    upstream_changes: dict[str, str] = field(default_factory=dict)
    upstream_note: str = ""

    @property
    def name(self):
        return self.files.get("SKILL.md", Outline()).meta.get("name") or self.root.name

    @property
    def description(self):
        return self.files.get("SKILL.md", Outline()).meta.get("description", "")

    @property
    def editable(self):
        return self.source in ("local", "override")

    @property
    def paths(self):
        return list(self.files)

    def resolve(self, current: str, href: str):
        raw, _, anchor = href.partition("#")
        choices = [posixpath.normpath(posixpath.join(posixpath.dirname(current), raw)),
                   posixpath.normpath(raw)] if raw else [current]
        for rel in choices:
            if rel not in self.files:
                if sys.platform == "win32":
                    rel = next((key for key in self.files if key.casefold() == rel.casefold()), rel)
                if rel not in self.files:
                    continue
            line = 1
            if anchor:
                for sym in walk(self.files[rel].symbols):
                    slug = re.sub(r"[^\w -]", "", sym.title).strip().lower().replace(" ", "-")
                    if sym.kind.startswith("h") and (slug == anchor.lower() or sym.title == anchor):
                        line = sym.line
                        break
            return rel, line
        return None

    def issues(self):
        result = []
        for rel, doc in self.files.items():
            for line, error in doc.errors:
                result.append((rel, line, error))
            for link in doc.links:
                if link.kind == "link" and not self.resolve(rel, link.href):
                    result.append((rel, link.line, f"未找到引用 · {link.href}"))
        if "SKILL.md" in self.notices:
            result.append(("SKILL.md", 1, self.notices["SKILL.md"]))
        if self.name != self.root.name:
            result.append(("SKILL.md", 1, f"名称与文件夹 {self.root.name} 不一致"))
        for item in self.skipped:
            result.append(("SKILL.md", 1, f"已跳过 · {item}"))
        return result


def _entries(path):
    with os.scandir(path) as it:
        return sorted(it, key=lambda item: (item.name.lower() != "skill.md", item.name.casefold()))


def _ignored(entry):
    return entry.name in IGNORE or entry.name.startswith(".skilltree-") or entry.name.endswith((".pyc", ".pyo"))


def index_skill(root, source, cancelled=lambda: False):
    skill = Skill(root, source)
    pending = [root]
    while pending and not cancelled():
        folder = pending.pop()
        try:
            entries = _entries(folder)
        except OSError as exc:
            skill.skipped.append(str(exc))
            continue
        for entry in entries:
            if cancelled():
                break
            if _ignored(entry):
                continue
            path = Path(entry.path)
            rel = path.relative_to(root).as_posix()
            try:
                if linked(path):
                    skill.skipped.append(rel)
                elif entry.is_dir(follow_symlinks=False):
                    pending.append(path)
                elif entry.is_file(follow_symlinks=False):
                    skill.files[rel] = Outline()
                    try:
                        data = TextFile.load(path)
                        skill.files[rel] = parse(rel, data.text)
                    except Problem as exc:
                        skill.notices[rel] = str(exc)
            except (OSError, RuntimeError) as exc:
                skill.skipped.append(f"{rel} · {exc}")
    return skill


@dataclass
class Catalog:
    skills: list[Skill] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def find(self, path):
        return next((s for s in self.skills if s.root == path), None)


def scan(layout: Layout, cancelled=lambda: False):
    """Discover packages by their exact entry filename. Never recurse into a package twice."""
    catalog = Catalog()
    seen = set()
    for kind, root in layout.roots():
        if not root.is_dir():
            continue
        pending = [root]
        while pending:
            if cancelled():
                return catalog
            folder = pending.pop()
            try:
                if folder in seen or linked(folder):
                    continue
                seen.add(folder)
                entries = _entries(folder)
                if any(e.name == "SKILL.md" and e.is_file(follow_symlinks=False) for e in entries):
                    item = index_skill(folder, kind, cancelled)
                    if kind in ("local", "override") and not layout.writable(folder):
                        item.source = "user"
                    catalog.skills.append(item)
                    continue
                for entry in entries:
                    if _ignored(entry) or entry.name in (".codex", ".agents"):
                        continue
                    if kind == "user" and entry.name == ".system":
                        continue
                    if entry.is_dir(follow_symlinks=False) and not entry.is_symlink():
                        pending.append(Path(entry.path))
            except (OSError, RuntimeError) as exc:
                catalog.errors.append(str(exc))
    catalog.skills.sort(key=lambda s: (list(SOURCES).index(s.source), s.name.lower(), str(s.root)))
    return catalog


def new_skill(layout, name, description):
    import json
    valid_name(name)
    if not description.strip():
        raise Problem("请填写技能说明。")
    folder = under(layout.workspace, f"skills/{name}")
    if not layout.writable(folder) or folder.exists():
        raise Problem(f"目标目录不可写或已存在 · {folder}")
    value = json.dumps(description.strip(), ensure_ascii=False)
    body = f"---\nname: {name}\ndescription: {value}\n---\n\n# {name}\n\n"
    atomic_write(folder / "SKILL.md", body.encode(), None)
    return folder


def new_file(skill: Skill, rel: str):
    if not skill.editable or any(x in IGNORE for x in PurePosixPath(rel).parts):
        raise Problem("不能在此目录新建文件。")
    target = under(skill.root, rel)
    if target.name.lower() == "skill.md" or target.suffix.lower() in BINARY:
        raise Problem("请使用普通文本文件名，技能入口已存在。")
    atomic_write(target, b"", None)
    return target.relative_to(skill.root).as_posix()

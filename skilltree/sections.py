"""Markdown section edits. Each edit includes the selected heading and all descendants."""

from dataclasses import dataclass
import posixpath
import re
from urllib.parse import quote

from .library import Problem
from .outline import parse, walk


@dataclass(frozen=True)
class Section:
    title: str
    level: int
    first: int   # one-based
    body: int
    end: int     # exclusive


def sections(text, rel):
    lines = text.splitlines()
    heads = [sym for sym in walk(parse(rel, text).symbols) if re.fullmatch("h[1-6]", sym.kind)]
    result = []
    for index, head in enumerate(heads):
        level = int(head.kind[1])
        end = next((x.line for x in heads[index+1:] if int(x.kind[1]) <= level), len(lines) + 1)
        body = head.line + 1
        if not re.match(r"^ {0,3}#{1,6}(?:\s|$)", lines[head.line-1]):
            # Setext headings may span multiple source lines.
            body = next((n + 2 for n in range(head.line, end - 1)
                         if re.fullmatch(r" {0,3}(=+|-+)\s*", lines[n])), body)
        result.append(Section(head.title, level, head.line, body, end))
    return result


def current_section(items, line):
    return next((s for s in reversed(items) if s.first <= line < s.end), None)


def siblings(items, current):
    peers = [s for s in items if s.level == current.level]
    previous = next((s for s in peers if s.end == current.first), None)
    following = next((s for s in peers if s.first == current.end), None)
    return previous, following


def title_line(value, level):
    if not value.strip() or "\n" in value or "\r" in value:
        raise Problem("请输入单行标题。")
    if level > 6:
        raise Problem("Markdown 最多支持六级标题。")
    return "#" * level + " " + value.strip()


def edit_section(text, rel, line, action, value=""):
    """Return (updated Markdown, line to reveal). Keep fenced examples untouched."""
    items = sections(text, rel)
    current = current_section(items, line)
    if not current:
        raise Problem("请先选择要编辑的 Markdown 章节。")
    lines = text.splitlines()
    start, end = current.first - 1, current.end - 1
    if not re.match(r"^ {0,3}#{1,6}(?:\s|$)", lines[start]) and current.body == current.first + 1:
        raise Problem("嵌套引用块中的标题请直接在源码里编辑。")
    if action == "rename":
        lines[start:current.body-1] = [title_line(value, current.level)]
        focus = current.first
    elif action in ("child", "reference"):
        if action == "child":
            value = title_line(value, current.level + 1)
        # Place the reference in this heading's body, before any child section.
        if action == "reference":
            end = next((s.first - 1 for s in items if s.first > current.first), end)
        prefix = [""] if end and lines[end - 1].strip() else []
        focus = end + len(prefix) + 1
        lines[end:end] = [*prefix, value, ""]
    elif action in ("up", "down"):
        previous, following = siblings(items, current)
        other = previous if action == "up" else following
        if not other:
            raise Problem("没有可交换的同级章节。")
        a, b = sorted((current, other), key=lambda s: s.first)
        first = lines[a.first-1:a.end-1]
        second = lines[b.first-1:b.end-1]
        # Preserve whitespace between siblings, not the final-newline status of a moved block.
        def split_gap(block):
            cut = len(block)
            while cut and not block[cut-1].strip():
                cut -= 1
            return block[:cut], block[cut:]
        first, gap = split_gap(first)
        second, tail = split_gap(second)
        lines[a.first-1:b.end-1] = second + gap + first + tail
        focus = a.first if current == b else a.first + len(second) + len(gap)
    else:
        raise ValueError(action)
    return "\n".join(lines) + ("\n" if text.endswith("\n") else ""), focus


def reference_text(rel, target, condition="", title=""):
    path = posixpath.relpath(target, posixpath.dirname(rel) or ".")
    link_title = (title.strip() or posixpath.basename(target)).replace("\\", "\\\\")
    link_title = link_title.replace("[", "\\[").replace("]", "\\]")
    return (condition.strip() + " " if condition.strip() else "") + f"[{link_title}]({quote(path, safe='/.-_')})"

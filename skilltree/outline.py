"""Source outlines with one-based line numbers. No skill code gets executed."""

from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from urllib.parse import unquote

import yaml
from markdown_it import MarkdownIt
from yaml.nodes import MappingNode, SequenceNode, ScalarNode


@dataclass
class Symbol:
    title: str
    line: int
    kind: str
    children: list[Symbol] = field(default_factory=list)
    href: str = ""


@dataclass
class Outline:
    symbols: list[Symbol] = field(default_factory=list)
    links: list[Symbol] = field(default_factory=list)
    errors: list[tuple[int, str]] = field(default_factory=list)
    meta: dict = field(default_factory=dict)
    body_line: int = 1


def walk(symbols):
    for node in symbols:
        yield node
        yield from walk(node.children)


def _yaml_nodes(node, offset, remaining, depth=0):
    if depth > 24 or remaining[0] <= 0:
        return []
    if isinstance(node, MappingNode):
        items = ((k, v, str(k.value) if isinstance(k, ScalarNode) else "…") for k, v in node.value)
    elif isinstance(node, SequenceNode):
        items = ((v, v, f"[{i}]") for i, v in enumerate(node.value))
    else:
        return []
    result = []
    for key, value, title in items:
        if remaining[0] <= 0:
            break
        remaining[0] -= 1
        if isinstance(value, ScalarNode) and value.value:
            title += "  ·  " + " ".join(value.value[:64].split())
        result.append(Symbol(title, key.start_mark.line + offset, "key",
                             _yaml_nodes(value, offset, remaining, depth + 1)))
    return result


def _yaml(text, out, offset=1, metadata=False):
    try:
        node = yaml.compose(text, Loader=yaml.SafeLoader)
        result = _yaml_nodes(node, offset, [1500])
        if metadata:
            if not isinstance(node, MappingNode):
                out.errors.append((offset, "YAML 元数据必须是键值表"))
            else:
                seen = set()
                for key, value in node.value:
                    if not isinstance(key, ScalarNode):
                        continue
                    if key.value in seen:
                        out.errors.append((offset + key.start_mark.line, f"重复字段 {key.value}"))
                    seen.add(key.value)
                    if isinstance(value, ScalarNode) and value.tag.endswith(":str"):
                        out.meta[key.value] = value.value.strip()
        return result
    except yaml.YAMLError as exc:
        line = getattr(getattr(exc, "problem_mark", None), "line", 0)
        out.errors.append((offset + line, "YAML · " + (getattr(exc, "problem", None) or str(exc))))
        return []


_CODE_PATH = re.compile(
    r"(?<![\w/:.-])(?:\.{1,2}/)*(?:(?:references|scripts|assets|agents)/[\w./+-]+\.\w+|"
    r"[\w.+-]+(?:/[\w.+-]+)*\.(?:md|py|sh|ps1|m?js|ts|yaml|json))(?:#[\w-]+)?(?![\w/])", re.I
)


def _links(token, line):
    # MarkdownIt maps inline paragraphs to a line range. Soft breaks locate the
    # individual links inside that range, including multi-line list items.
    inside_link = False
    for child in token.children or ():
        if child.type in ("softbreak", "hardbreak"):
            line += 1
            continue
        if child.type == "link_open":
            inside_link = True
            targets = [child.attrGet("href") or ""]
        elif child.type == "link_close":
            inside_link = False
            continue
        elif child.type == "image":
            targets = [child.attrGet("src") or ""]
        elif child.type == "code_inline" and not inside_link:
            targets = [m.group() for m in _CODE_PATH.finditer(child.content.replace("\\", "/"))]
        elif child.type == "text" and not inside_link:
            targets = [m.group() for m in _CODE_PATH.finditer(child.content)
                       if m.group().startswith(("references/", "scripts/", "assets/", "agents/"))]
        else:
            continue
        for href in targets:
            if href and not re.match(r"^(?:[a-zA-Z][\w+.-]*:|[/\\])", href):
                href = unquote(href).replace("\\", "/")
                kind = "link" if child.type in ("link_open", "image") else "mention"
                yield Symbol(href, line, kind, href=href)


def _markdown(text: str, out: Outline, entry: bool):
    lines = text.splitlines()
    start = 0
    if lines and lines[0].rstrip() == "---":
        end = next((i for i in range(1, len(lines)) if lines[i].rstrip() in ("---", "...")), None)
        if end is not None:
            keys = _yaml("\n".join(lines[1:end]), out, offset=2, metadata=True)
            out.symbols.append(Symbol("元数据", 1, "yaml", keys))
            start = end + 1
            out.body_line = start + 1
        elif entry:
            out.errors.append((1, "缺少元数据结束标记 ---"))
    if entry:
        for key in ("name", "description"):
            if not out.meta.get(key):
                out.errors.append((1, f"缺少有效的 {key} 字符串"))
    tokens = MarkdownIt("commonmark").parse("\n".join(lines[start:]))
    headings = []
    items = []
    for i, token in enumerate(tokens):
        line = token.map[0] + 1 + start if token.map else 1
        if token.type == "list_item_close":
            items.pop()
            continue
        if token.type == "heading_open" and not items:
            depth = int(token.tag[1])
            while headings and headings[-1][0] >= depth:
                headings.pop()
            parent = headings[-1][1].children if headings else out.symbols
            title = tokens[i + 1].content.strip() or "空标题"
            symbol = Symbol(title, line, token.tag)
            parent.append(symbol)
            headings.append((depth, symbol))
            continue
        parent = (items[-1].children if items else
                  headings[-1][1].children if headings else out.symbols)
        if token.type == "list_item_open":
            title = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s*", "", lines[line - 1]).strip()
            item = Symbol(title[:100] or "列表项", line, "item")
            parent.append(item)
            items.append(item)
        elif token.type == "inline":
            for link in _links(token, line):
                parent.append(link)
                out.links.append(link)
        elif token.type == "fence":
            parent.append(Symbol(token.info or "代码块", line, "code"))


def _python(text, out):
    def visit(node, parent):
        for child in ast.iter_child_nodes(node):
            into = parent
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                kind = "class" if isinstance(child, ast.ClassDef) else "def"
                sym = Symbol(child.name + ("()" if kind == "def" else ""), child.lineno, kind)
                parent.append(sym)
                into = sym.children
            if isinstance(child, (ast.stmt, ast.ExceptHandler, ast.match_case)):
                visit(child, into)

    try:
        visit(ast.parse(text), out.symbols)
    except SyntaxError as exc:
        out.errors.append((exc.lineno or 1, f"Python · {exc.msg}"))
        # Maintain navigation while the document is temporarily invalid.
        parents = []
        for i, line in enumerate(text.splitlines(), 1):
            m = re.match(r"^(\s*)(?:async\s+)?(class|def)\s+(\w+)", line)
            if m:
                level = len(m[1].expandtabs())
                while parents and parents[-1][0] >= level:
                    parents.pop()
                sym = Symbol(m[3] + ("()" if m[2] == "def" else ""), i, m[2])
                (parents[-1][1].children if parents else out.symbols).append(sym)
                parents.append((level, sym))


_DECLARATIONS = {
    "js": r"^\s*(?:export\s+)?(?:default\s+)?(?:declare\s+)?(?:async\s+)?"
          r"(?:(class|interface|type|enum|function)\s+([\w$]+)|"
          r"(?:const|let|var)\s+([\w$]+)\s*=\s*(?:async\s*)?(?:function|\([^)]*\)\s*=>|\w+\s*=>))",
    "ps1": r"^\s*(?i:(class|function|filter|enum))\s+([\w:-]+)",
    "sh": r"^\s*(?:function\s+)?([\w-]+)\s*\(\s*\)\s*\{",
    "toml": r"^\s*\[+([^\]]+)\]",
}


def parse(path: str, text: str) -> Outline:
    out = Outline()
    ext = PurePosixPath(path).suffix.lower().lstrip(".")
    try:
        if ext in ("md", "mdx", "markdown"):
            _markdown(text, out, path == "SKILL.md")
        elif ext in ("py", "pyw", "pyi"):
            _python(text, out)
        elif ext in ("yaml", "yml", "json"):
            if ext == "json":
                try:
                    json.loads(text)
                except json.JSONDecodeError as exc:
                    out.errors.append((exc.lineno, "JSON · " + exc.msg))
            out.symbols = _yaml(text, out)
        else:
            if ext in ("tsx", "jsx", "ts", "mts", "cjs", "mjs"):
                ext = "js"
            if ext in _DECLARATIONS:
                regex = re.compile(_DECLARATIONS[ext])
                for number, line in enumerate(text.splitlines(), 1):
                    if m := regex.search(line):
                        kind = "class" if (m[1] or "").lower() in ("class", "interface", "enum") else "def"
                        out.symbols.append(Symbol(m[m.lastindex], number, "key" if ext == "toml" else kind))
    except (RecursionError, ValueError, OverflowError) as exc:
        out.errors.append((1, f"结构解析失败 · {exc}"))
    return out

import unittest

from skilltree.graph import graph_data
from skilltree.library import Problem, scan, index_skill, new_skill, new_file, under, TextFile, atomic_write
from skilltree.outline import parse, walk
from skilltree.sections import edit_section, sections, reference_text
from .support import Sandbox


class StructureTests(unittest.TestCase):
    def test_markdown_hierarchy_and_link_lines(self):
        data = """---
name: demo
description: >
  Multi-line description.
metadata:
  author: 测试
---
# Root
### Skip a level
- Step
  - Nested [detail](references/测试.md)
    and `scripts/task.py`

~~~md
# not a heading
[x](fake.md)
~~~

## Last
"""
        o = parse("SKILL.md", data)
        self.assertEqual([], o.errors)
        self.assertEqual("Multi-line description.", o.meta["description"])
        self.assertEqual([("yaml", 1), ("h1", 8)], [(s.kind, s.line) for s in o.symbols])
        root = o.symbols[1]
        self.assertEqual(["Skip a level", "Last"], [s.title for s in root.children])
        self.assertEqual("item", root.children[0].children[0].children[0].kind)
        self.assertEqual([("references/测试.md", 11), ("scripts/task.py", 12)],
                         [(s.href, s.line) for s in o.links])
        self.assertNotIn("not a heading", [s.title for s in walk(o.symbols)])

    def test_markdown_skip_remote_and_handle_definitions(self):
        text = "# Header\n[a][ref] ![b](image.png) [c](https://example.com) [d](file:///abc.md)\n\n[ref]: abc.md"
        self.assertEqual(["abc.md", "image.png"], [s.href for s in parse("a.md", text).links])

    def test_malformed_metadata(self):
        for data in ["# abc", "---\nname: xyz\n", "---\nname: [a\n---", "---\nname: a\nname: b\ndescription: ok\n---"]:
            self.assertTrue(parse("SKILL.md", data).errors)
        self.assertFalse(parse("notes.md", "# ok").errors)

    def test_python_decorated_async_and_fallback(self):
        src = "class T:\n    @classmethod\n    async def task(cls):\n        def inner(): pass\n"
        for text in [src, src+"unfinished = ("]:
            out = parse("script.py", text)
            self.assertEqual([("T", 1), ("task()", 3), ("inner()", 4)],
                             [(s.title, s.line) for s in walk(out.symbols)])
            self.assertEqual(bool(out.errors), text != src)
            self.assertEqual("inner()", out.symbols[0].children[0].children[0].title)

    def test_other_structured_files(self):
        out = parse("agents/openai.yaml", "interface:\n  display_name: 例子\n  options:\n    - one\n")
        self.assertEqual(4, len(list(walk(out.symbols))))
        self.assertTrue(parse("demo.json", '{"a": ,}').errors)
        self.assertFalse(parse("x.yaml", "thing: &a [*a]").errors)
        for path, sample, name in [("go.ps1", "Function Get-Items {", "Get-Items"),
                                   ("x.sh", "hello() {", "hello"), ("x.ts", "export class Widget {}", "Widget"),
                                   ("x.js", "const pick = () => 1", "pick"),
                                   ("x.toml", "[[skills.config]]", "skills.config")]:
            self.assertEqual(name, parse(path, sample).symbols[0].title)

    def test_reorder_nested_and_preserve_fence(self):
        text = "# R\n\n## A\n\n### Inner\n\n~~~\n## fake\n~~~\n\n## B\n\nlast"
        down, focus = edit_section(text, "a.md", 3, "down")
        self.assertEqual(["R", "B", "A", "Inner"], [s.title for s in sections(down, "a.md")])
        self.assertIn("~~~\n## fake\n~~~", down)
        self.assertEqual(text, edit_section(down, "a.md", focus, "up")[0])
        with self.assertRaises(Problem):
            edit_section(text, "a.md", 1, "up")

    def test_setext_title_child_and_link_insertion(self):
        text = "Topic\n=====\n\nBody.\n"
        rename, _ = edit_section(text, "a.md", 1, "rename", "新标题")
        self.assertTrue(rename.startswith("# 新标题\n\nBody."))
        child, _ = edit_section(rename, "a.md", 1, "child", "流程")
        ref = reference_text("references/a.md", "scripts/path (2).py", "when needed", "Run")
        self.assertEqual("when needed [Run](../scripts/path%20%282%29.py)", ref)
        updated, _ = edit_section(child, "a.md", 1, "reference", ref)
        self.assertLess(updated.index(ref), updated.index("## 流程"))

    def test_reference_anchor_line(self):
        from skilltree.library import Skill
        from pathlib import Path
        skill = Skill(Path(), "local", {"folder/ref.md": parse("ref.md", "# A\n\n## More docs")})
        self.assertEqual(("folder/ref.md", 3), skill.resolve("folder/a.md", "ref.md#more-docs"))
        self.assertIsNone(skill.resolve("folder/a.md", "../../SKILL.md"))


class LibraryTests(Sandbox):
    def test_roots_and_ignored_caches(self):
        l = self.layout
        for base in (l.workspace / "dir", l.workspace / ".agents/skills", l.codex / "skills",
                     l.codex / "skills/.system", l.user / ".agents/skills", l.codex / "plugins/cache/p/v/skills",
                     l.workspace / ".skilltree/upstream", l.workspace / ".venv", l.workspace / "overrides"):
            self.example(folder=base)
        c = scan(l)
        self.assertFalse(c.errors)
        self.assertCountEqual(["local", "override", "user", "user", "project", "system", "plugin"],
                              [s.source for s in c.skills])
        self.assertEqual(2, sum(s.editable for s in c.skills))
        self.assertEqual(0, len(scan(l, lambda: True).skills))

    def test_invalid_binary_large(self):
        root = self.example()
        (root / "raw").write_bytes(b"\x00\x01\xff")
        (root / "asset.txt").write_bytes(b"a" * (1024*1024 + 1))
        s = index_skill(root, "local")
        self.assertEqual({"raw", "asset.txt"}, set(s.notices))

    def test_make_skill_and_escape_guards(self):
        for name in ["../some", "C:file", "Bad", "aux", "a--b", "spaces here"]:
            with self.assertRaises(Problem):
                new_skill(self.layout, name, "text")
        folder = new_skill(self.layout, "read-it", 'A: "quoted" description')
        with self.assertRaises(Problem):
            new_skill(self.layout, "read-it", "duplicate")
        s = index_skill(folder, "local")
        self.assertEqual(s.description, 'A: "quoted" description')
        for name in ("a/../../out", "C:\\test", "x:stream", "/root", "folder/COM1.md", "SKILL.md"):
            with self.assertRaises(Problem):
                new_file(s, name)
        self.assertEqual("references/example.md", new_file(s,"references/example.md"))
        with self.assertRaises(Problem):
            new_file(s, "references/example.md")
        with self.assertRaises(Problem):
            new_file(index_skill(folder, "system"), "no.txt")

    def test_optimistic_save_and_encoding(self):
        path = self.root / "temp.md"
        original = b"\xef\xbb\xbftest\r\nline\r\n"
        atomic_write(path, original, None)
        f = TextFile.load(path)
        self.assertEqual(f.text, "test\nline\n")
        self.assertEqual(f.encode(f.text), original)
        path.write_bytes(b"external")
        with self.assertRaises(Problem):
            atomic_write(path, b"new", f.raw)
        self.assertEqual(path.read_bytes(), b"external")

    def test_graph_cycles_mentions_and_missing(self):
        root = self.example()
        (root / "SKILL.md").write_bytes((root / "SKILL.md").read_bytes() +
            b"[A](a.md)\n[not found](missing.md)\n`references/example.md`\n")
        (root / "a.md").write_bytes(b"[loop](SKILL.md)\n")
        (root / "unconnected.md").write_bytes(b"# Other")
        s = index_skill(root, "local")
        pos, edges = graph_data(s, "SKILL.md")
        self.assertEqual(3, len(pos))
        self.assertEqual(3, len(edges))
        self.assertEqual(4, len(graph_data(s, "SKILL.md", True)[0]))
        self.assertEqual(1, len(s.issues()))
        self.assertIn("missing.md", s.issues()[0][2])

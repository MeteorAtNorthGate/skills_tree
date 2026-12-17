"""UI for non-destructive import, three-way review, deployment and removal."""

from difflib import unified_diff
from functools import wraps

from PyQt6.QtCore import QUrl, Qt
from PyQt6.QtGui import QDesktopServices, QSyntaxHighlighter, QColor
from PyQt6.QtWidgets import (QApplication, QMenu, QMessageBox, QDialog, QTabWidget, QPlainTextEdit,
                             QSplitter, QListWidget, QListWidgetItem)

from .deploy import plan_deploy, receipt_path
from .library import Problem
from .merge import prepare_merge, as_text
from .navigation import col, row, rule
from .storage import copy_to_workspace, changes
from .style import label, button, icon, file_icon


def guarded(fn):
    @wraps(fn)
    def invoke(window, *args, **kwargs):
        try:
            return fn(window, *args, **kwargs)
        except (Problem, OSError, ValueError, RuntimeError) as exc:
            window.warning(exc)
    return invoke


class DiffColors(QSyntaxHighlighter):
    def highlightBlock(self, text):
        color = {"+": "#08765d", "-": "#bd3e41", "@": "#375ec5"}.get(text[:1])
        if color:
            self.setFormat(0, len(text.encode("utf-16-le")) // 2, QColor(color))


def plain(data):
    if data is None:
        return "（此版本中没有该文件）"
    value = as_text(data)
    if value is None or len(data) > 1024 * 1024:
        return f"（二进制或大文件，{len(data):,} 字节）"
    return value


def diff_text(a, b, old_name, new_name):
    if a == b:
        return "内容相同"
    if any(raw is not None and (len(raw) > 1024 * 1024 or as_text(raw) is None) for raw in [a, b]):
        return f"{old_name}   ·   {len(a or b''):,} 字节\n{new_name}   ·   {len(b or b''):,} 字节\n\n二进制或大文件已变化。"
    before, after = as_text(a or b""), as_text(b or b"")
    result = unified_diff(before.splitlines(), after.splitlines(), fromfile=old_name, tofile=new_name, lineterm="")
    return "\n".join(result) or "文件内容、编码或换行格式发生变化。"


class Review(QDialog):
    """Explicit per-file conflict resolution. Closing never writes changes."""

    def __init__(self, owner, title, details, before, after, action, plan=None, base=None):
        super().__init__(owner)
        self.setWindowTitle(title)
        self.setMinimumSize(730, 470)
        self.resize(min(owner.width() - 40, 1050), min(owner.height() - 40, 730))
        self.before, self.after = before or {}, after if after is not None else {}
        self.plan = plan
        self.base = base or {}
        self.paths = sorted((changes(self.base, plan.upstream) if plan else changes(before, after)).keys())
        self.active = None
        self.drafts = {}
        root = col(self, 18, 12)
        root.addWidget(label(title, "title"))
        info = label(details, "sub")
        info.setWordWrap(True)
        info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        root.addWidget(info)
        root.addWidget(rule())
        split = QSplitter()
        split.setHandleWidth(1)
        self.file_list = QListWidget()
        self.file_list.setMinimumWidth(175)
        self.file_list.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        for path in self.paths:
            it = QListWidgetItem(file_icon(path), path)
            it.setToolTip(path)
            self.file_list.addItem(it)
        split.addWidget(self.file_list)
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane {border:1px solid #dfe4ef;}
            QTabBar::tab {border:none; background:#f3f6fa; padding:7px 12px; color:#526581;}
            QTabBar::tab:selected {background:#e2ebff; color:#2254c8;}
        """)
        self.diff = self.add_tab("变更对比")
        self.colors = DiffColors(self.diff.document())
        self.local = self.add_tab("本地版本" if plan else "操作前")
        if plan:
            self.old = self.add_tab("原始基线")
            self.incoming = self.add_tab("最新上游")
        self.result = self.add_tab("合并结果" if plan else "操作后")
        split.addWidget(self.tabs)
        split.setSizes([280, 710])
        root.addWidget(split, 1)
        if plan:
            local_btn = button("保留本地", role="border")
            up_btn = button("使用上游", role="border")
            edit_btn = button("编辑结果", role="border")
            self.mark = button("确认编辑", role="accent")
            local_btn.clicked.connect(lambda: self.resolve("local"))
            up_btn.clicked.connect(lambda: self.resolve("upstream"))
            edit_btn.clicked.connect(self.edit)
            self.mark.clicked.connect(lambda: self.resolve("edited"))
            self.edit_btn = edit_btn
            root.addLayout(row(None, local_btn, up_btn, edit_btn, self.mark))
        self.hint = label("", "sub")
        self.ok = button(action, role="primary")
        self.ok.clicked.connect(self.accept)
        cancel = button("取消", role="border")
        cancel.clicked.connect(self.reject)
        root.addLayout(row(self.hint, None, cancel, self.ok))
        self.file_list.currentRowChanged.connect(self.show_file)
        self.file_list.setCurrentRow(0)
        self.update_state()

    def add_tab(self, name):
        edit = QPlainTextEdit()
        edit.setReadOnly(True)
        edit.setStyleSheet("font-family:'Consolas','Microsoft YaHei UI'; font-size:14px;")
        edit.document().setDocumentMargin(12)
        self.tabs.addTab(edit, name)
        return edit

    def show_file(self, i):
        if i < 0 or i >= len(self.paths):
            return
        if self.active and not self.result.isReadOnly():
            self.drafts[self.active] = self.result.toPlainText()
        path = self.active = self.paths[i]
        a, b = self.before.get(path), self.after.get(path)
        self.local.setPlainText(plain(a))
        self.result.setReadOnly(True)
        if self.plan:
            u = self.plan.upstream.get(path)
            self.old.setPlainText(plain(self.base.get(path)))
            self.incoming.setPlainText(plain(u))
            self.mark.setEnabled(path in self.drafts)
            self.edit_btn.setEnabled(all(raw is None or (as_text(raw) is not None and len(raw) <= 1024 * 1024)
                                          for raw in (a, b, u)))
            self.result.setReadOnly(path not in self.drafts)
            if path in self.plan.conflicts:
                self.diff.setPlainText(diff_text(a, u, "本地版本", "最新上游"))
            else:
                self.diff.setPlainText(diff_text(a, b, "本地版本", "合并结果"))
        else:
            self.diff.setPlainText(diff_text(a, b, "操作前", "操作后"))
        self.result.setPlainText(self.drafts.get(path, plain(b)))
        self.update_state()

    def edit(self):
        self.tabs.setCurrentWidget(self.result)
        if self.active not in self.drafts and self.active not in self.after:
            self.result.clear()
        self.drafts[self.active] = self.result.toPlainText()
        self.result.setReadOnly(False)
        self.result.setFocus()
        self.mark.setEnabled(True)
        self.update_state()

    def resolve(self, choice):
        path = self.active
        text = self.result.toPlainText()
        self.plan.choose(path, choice, text)
        self.result.setReadOnly(True)
        self.drafts.pop(path, None)
        self.show_file(self.file_list.currentRow())

    def update_state(self):
        changed = changes(self.before, self.after)
        unresolved = (self.plan.conflicts if self.plan else set()) | self.drafts.keys()
        for i, path in enumerate(self.paths):
            state = (self.plan.reasons.get(path, "双方一致") if self.plan else changed.get(path, "不变"))
            if path in self.drafts:
                state = "编辑中"
            item = self.file_list.item(i)
            item.setText(f"{state}    {path}")
            if path in unresolved:
                item.setIcon(icon("warn", "#c87123"))
            else:
                item.setIcon(file_icon(path))
        self.ok.setEnabled(not unresolved)
        self.hint.setText(f"{len(changed)} 个文件将变化" +
                          (f"   ·   还有 {len(unresolved)} 个文件需确认" if unresolved else ""))


@guarded
def copy_skill(w):
    if w.busy or not w.skill or w.skill.editable:
        return
    system = w.skill.source == "system"
    target = w.layout_info.workspace / ("overrides" if system else "skills") / w.skill.name
    text = (f"复制整个技能目录到\n{target}\n\n" +
            ("同时保存官方原始版本，供后续三方合并。" if system else "以后在工作区编辑这个独立副本。") +
            "\n不会改动源文件或 Codex 配置。")
    if QMessageBox.question(w, "复制到工作区", text) != QMessageBox.StandardButton.Yes:
        return
    dest = copy_to_workspace(w.layout_info, w.skill)
    w.rescan((dest, w.rel, w.here()[2]), f"已复制到工作区 · {dest}")


@guarded
def merge(w):
    if not w.confirm():
        return
    plan = prepare_merge(w.layout_info, w.skill)
    if plan.base == plan.upstream:
        w.notify("当前内置技能与已记录的上游版本一致。")
        return
    mode = "快进" if plan.local == plan.base else "三方合并"
    details = (f"{mode}  ·  {plan.name}   /   比较上次的官方基线、本地副本与当前内置目录。\n"
               "请核对脚本和引用变化。应用后只更新工作区，注入需要单独操作。")
    dialog = Review(w, "合并官方更新", details, plan.local, plan.result, "应用到工作区", plan, plan.base)
    if dialog.exec():
        plan.apply(w.layout_info)
        w.rescan(feedback=f"已合并到工作区 · {plan.name}  ·  检查后可重新注入")


@guarded
def publish(w, undo=False):
    if w.busy or not w.skill or not w.skill.editable or not w.confirm():
        return
    p = plan_deploy(w.layout_info, w.skill, undo=undo)
    if p.after == p.before and not p.config_changed:
        w.notify("已注入，目标内容与工作区一致。")
        return
    title = "撤回注入" if undo else "注入到 Codex"
    message = (f"{'移除受管副本' if undo else '写入个人技能目录'}   ·   {p.destination}\n")
    if p.config_changed:
        message += (f"{'移除本工具添加的规则' if undo else '仅按绝对路径禁用同名内置版本'}"
                    f"   ·   {p.layout.codex / 'config.toml'}\n"
                    f"匹配文件   ·   {p.layout.codex / 'skills' / '.system' / p.name / 'SKILL.md'}\n")
    else:
        message += "保留当前 config.toml，内置目录和插件缓存不变。\n"
    if not undo and (issues := w.skill.issues()):
        message += f"技能检查有 {len(issues)} 条提示，请核对。首条为 {issues[0][2]}\n"
    message += "操作后请在新的 Codex 会话中检查加载状态。"
    dialog = Review(w, title, message, p.before, p.after, "确认撤回" if undo else "确认注入")
    if dialog.exec():
        p.apply()
        outcome = "已撤回注入" if undo else "已注入"
        w.rescan(feedback=f"{outcome} · {p.name}  ·  请在新 Codex 会话中检查")


@guarded
def show_menu(w, position=None):
    menu = QMenu(w)
    skill = w.skill
    if skill.editable:
        if skill.source == "override":
            menu.addAction(icon("refresh"), "合并官方更新…", lambda: merge(w))
        if receipt_path(w.layout_info, skill.root.name).exists():
            menu.addAction(icon("undo"), "撤回注入…", lambda: publish(w, undo=True))
        menu.addAction(icon("newfile"), "新建文件…", w.create_file)
        menu.addSeparator()
    menu.addAction(icon("open"), "打开技能目录", lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(skill.root))))
    menu.addAction(icon("copy"), "复制文件路径", lambda: QApplication.clipboard().setText(str(skill.root / w.rel)))
    history = w.layout_info.state / "history" / skill.root.name
    if history.is_dir():
        menu.addAction(icon("folder"), "查看备份", lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(history))))
    menu.exec(position or w.more.mapToGlobal(w.more.rect().bottomLeft()))
    menu.deleteLater()

"""Preview, install and undo the GUI skills, routing guidance and plugin rules."""
import argparse
import json
from pathlib import Path
import sys
import tomllib

from common import packages, ROOT
sys.path.insert(0,str(ROOT))
from skilltree.deploy import plan_deploy, receipt_path
from skilltree.library import Layout, Problem, Skill, atomic_write, index_skill, under
from skilltree.storage import snapshot

BEGIN = "# GUI Atlas - managed entries begin"
END = "# GUI Atlas - managed entries end"
OFFICIAL = ("sites","visualize")
GUIDANCE = """<!-- GUI Atlas routing begin -->
## GUI 设计

在本地项目中创建或改进网页、桌面界面或交互式可视化时，先读取并遵循 `gui-design` 的 `SKILL.md`。用户指定风格时也先执行总则，并保留指定风格。
需要风格设计时，按总则的索引只读取选中的 `style-*` 文件，已加载的无需重读。不涉及界面的任务跳过此流程。
<!-- GUI Atlas routing end -->
"""


def guidance_plan(layout, undo=False):
    """Own only our exact Markdown block. Preserve user bytes, including newlines."""
    path = under(layout.codex, "AGENTS.md")
    before = path.read_bytes() if path.exists() else None
    raw = before or b""
    raw.decode("utf-8-sig")
    nl = b"\r\n" if b"<!-- GUI Atlas routing begin -->\r\n" in raw or (
        b"<!-- GUI Atlas routing begin -->" not in raw and b"\r\n" in raw
    ) else b"\n"
    block = GUIDANCE.encode().replace(b"\n", nl)
    marker = b"<!-- GUI Atlas routing "
    if marker in raw:
        if raw.count(marker) != 2 or raw.count(block) != 1:
            raise Problem("GUI Atlas guidance in AGENTS.md was edited. Check it before updating.")
        if not undo:
            return path, before, before
        if raw == block:
            return path, before, None
        owned = nl * 2 + block if nl * 2 + block in raw else block
        return path, before, raw.replace(owned, b"", 1)
    if undo:
        return path, before, before
    return path, before, block if before is None else raw + nl * 2 + block


def update_guidance(path, before, after):
    if before == after:
        return
    if after is None:
        if under(path.parent, "AGENTS.md").read_bytes() != before:
            raise Problem("AGENTS.md changed during installation")
        path.unlink()
    else:
        atomic_write(path, after, before)


def targets(layout):
    base = under(layout.codex,"plugins/cache/openai-curated-remote")
    found = []
    for plugin in OFFICIAL:
        for path in sorted((base/plugin).glob(f"*/skills/{plugin}/SKILL.md")):
            path = under(layout.codex,path.relative_to(layout.codex).as_posix())
            if index_skill(path.parent,"plugin").name!=plugin:
                raise Problem(f"Unexpected plugin identity at {path}")
            found.append(path)
    return found


def rules(raw):
    data=tomllib.loads(raw.decode("utf-8-sig"))
    result=data.get("skills",{}).get("config",[])
    if not isinstance(result,list) or not all(isinstance(v,dict) for v in result):
        raise Problem("Unexpected skills.config")
    return result


def config_plan(layout,undo=False):
    """Require an exact marker block for removal. Leave unrelated TOML bytes untouched."""
    cfg=under(layout.codex,"config.toml")
    before=cfg.read_bytes() if cfg.exists() else None
    raw=before or b""
    nl="\r\n" if b"\r\n" in raw else "\n"
    def block(paths):
        if not paths:
            return b""
        lines=["","",BEGIN]
        for path in paths:
            lines+=["[[skills.config]]","path = "+json.dumps(str(path),ensure_ascii=False),"enabled = false"]
        lines.extend([END,""])
        return nl.join(lines).encode()
    rules(raw)
    base=raw
    if BEGIN.encode() in raw or END.encode() in raw:
        if raw.count(BEGIN.encode())!=1 or raw.count(END.encode())!=1:
            raise Problem("Expected one managed block")
        chunk=raw.split(BEGIN.encode())[1].split(END.encode())[0]
        paths=[Path(rule["path"]) for rule in rules(chunk)]
        for path in paths:
            root=layout.codex/"plugins/cache/openai-curated-remote"
            parts=path.relative_to(root).parts
            if len(parts)!=5 or parts[0] not in OFFICIAL or parts[2:]!=("skills",parts[0],"SKILL.md"):
                raise Problem("Unexpected managed rule")
        old=block(paths)
        if not old or raw.count(old)!=1:
            raise Problem("Managed block edited outside the tool")
        base=raw.replace(old,b"",1)
    old_rules=rules(base)
    paths=[]
    if not undo:
        for target in targets(layout):
            matches=[rule for rule in old_rules if rule.get("name")==target.parent.name or
                     (isinstance(rule.get("path"),str) and Path(rule["path"])==target)]
            if not matches or matches[-1].get("enabled",True):
                paths.append(target)
    after=base+block(paths)
    if rules(after)!=old_rules+[{"path":str(p),"enabled":False} for p in paths]:
        raise Problem("TOML check failed")
    return cfg,before,after,paths


def process(layout,operation):
    undo=operation.endswith("undo")
    cfg,before,after,paths=config_plan(layout,undo)
    guide,old_guide,new_guide=guidance_plan(layout,undo)
    names=packages(layout.workspace)
    plans=[]
    # Publish the indexed files before switching the guide. Validate all receipts
    # before touching either the old names or the new ones.
    for name in names if undo else [*names[1:], names[0]]:
        if undo and not receipt_path(layout,name).exists():
            continue
        source=under(layout.workspace,f"skills/{name}")
        plan=plan_deploy(layout,index_skill(source,"local"),undo=undo)
        plans.append(plan)
    retired=[]
    for name in names[1:]:
        legacy="gui-"+name.removeprefix("style-")
        source=under(layout.workspace,f"skills/{legacy}")
        if legacy=="gui-design" or source.exists() or not receipt_path(layout,legacy).exists():
            continue
        # The original workspace folder was renamed. The old receipt still
        # authenticates its path and the exact installed tree for withdrawal.
        plans.append(plan_deploy(layout,Skill(source,"local"),undo=True))
        retired.append(legacy)
    if any(plan.config_changed or plan.old_config!=before for plan in plans):
        raise Problem("Unexpected config change")
    print("Destination",layout.codex/"skills")
    print("Skills",len(plans)-len(retired),"changes",sum(p.before!=p.after for p in plans if p.name not in retired))
    if retired:
        print("Retire managed legacy copies",len(retired),*retired)
    print("Guidance",guide,"change",old_guide!=new_guide)
    override=under(layout.codex,"AGENTS.override.md")
    if override.is_file() and override.read_bytes().strip():
        print("Warning: AGENTS.override.md takes precedence over AGENTS.md")
    print("Config change", (before or b"")!=after)
    for path in paths:
        print("Disable",path)
    if operation.startswith("preview"):
        return
    for plan in plans:
        plan.apply()
        if snapshot(plan.destination)!=plan.after:
            raise Problem(f"Verification failed for {plan.name}")
    update_guidance(guide,old_guide,new_guide)
    try:
        if (before or b"")!=after:
            atomic_write(cfg,after,before)
    except Exception:
        update_guidance(guide,new_guide,old_guide)
        raise
    if (cfg.read_bytes() if cfg.exists() else b"")!=after:
        raise Problem("Config verification failed")
    if (guide.read_bytes() if guide.exists() else None)!=new_guide:
        raise Problem("AGENTS.md verification failed")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("operation",choices=["preview","apply","preview-undo","undo"],nargs="?",default="preview")
    args=parser.parse_args()
    process(Layout.default(ROOT),args.operation)

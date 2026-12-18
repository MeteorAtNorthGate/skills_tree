"""Verify session evidence and copy only screenshots and compact audit data. Never run submissions."""
import argparse
import ast
import base64
import json
import sys
import re
import shutil
import struct
from common import HERE, ROOT, LABS, sha, save, SHOTS, experiment_style
sys.path.insert(0,str(ROOT))
from skilltree.storage import snapshot, digest

def rendered(text):
    """Handle UTF-8 as well as CLI reads using unicode_escape or json.dumps."""
    yield text
    if "\\u" in text:
        yield re.sub(r"\\u([0-9a-fA-F]{4})", lambda m:chr(int(m[1],16)),text)


def read_evidence(lab, record):
    finish=json.loads((lab/"finish.json").read_text("utf8"))
    assert finish["completed"] and finish["exit"]==0
    events=lab/f"events-{finish['attempt']}.jsonl"
    items=[event["item"] for line in events.read_text("utf8").splitlines()
           if (event:=json.loads(line)).get("type")=="item.completed"]
    reads=[]
    for item in items:
        if item["type"]=="file_change":
            break
        if item["type"]=="command_execution" and item.get("exit_code")==0:
            reads.extend(rendered(item.get("aggregated_output","")))
    evidence={}
    for name in record["skills"]:
        path=lab/"app/.agents/skills"/name
        assert digest(snapshot(path,clean=True))==record["skills"][name]
        body=(path/"SKILL.md").read_text("utf8")
        payload=base64.b64encode((path/"SKILL.md").read_bytes()).decode("ascii")
        encoded=any(payload in read for read in reads)
        if encoded:
            reads.append(base64.b64decode(payload,validate=True).decode("utf8"))
        samples=[line[0:12] for line in body.splitlines() if len(line)>20 and not line.startswith(("name:","description:","#"))]
        hits=sum(any(sample in read for read in reads) for sample in samples)
        evidence[name]={"body_samples":len(samples),"samples_before_edits":hits,
                        "exact_base64_read":encoded}
    return {"thread":finish["thread"],"seconds":finish["seconds"],"successful_attempt":finish["attempt"],
            "reads":evidence,"image_views":sum(i.get("tool")=="view_image" for i in items)}


def collect(batch,name):
    lab=LABS/batch/name
    app=lab/"app"
    record=json.loads((lab/"manifest.json").read_text("utf8"))
    assert name==record["case"]
    experiment_style(record)
    for file,h in record["inputs"].items():
        assert sha(app/file)==h, file
    for brief in (HERE/"briefs").glob("*.md"):
        assert sha(brief)==record["inputs"][brief.name]
    evidence=read_evidence(lab,record)
    web=json.loads((app/"preview/web.json").read_text("utf8"))
    assert web["id"]==(app/"preview/web.request").read_text("utf8") and not web["errors"] and not web.get("error")
    qt=json.loads((app/"preview/desktop.json").read_text("utf8"))
    shots={}
    for file,expected in SHOTS.items():
        png=app/"preview"/(file+".png")
        with png.open("rb") as f:
            header=f.read(24)
        assert header.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II",header[16:])==expected,(png,header)
        screen=(web if file.startswith("web") else qt)[file]
        assert tuple(screen["size"])==expected
        shots[file]={"sha256":sha(png),**screen}
    source={}
    for file in sorted(app.rglob("*")):
        rel=file.relative_to(app)
        if set(rel.parts)&{"__pycache__","dist","preview",".agents","node_modules",".git"} or rel.as_posix() in record["inputs"]:
            continue
        if file.is_file():
            source[rel.as_posix()]=sha(file)
    assert "main.py" in source and "main.jsx" in source
    ast.parse((app/"main.py").read_text("utf-8-sig"))
    output=HERE/"results"/name
    output.mkdir(exist_ok=True,parents=True)
    for shot in shots:
        src=app/"preview"/(shot+".png")
        dst=output/src.name
        if dst.exists() and sha(dst)!=sha(src):
            raise ValueError(f"Preserve earlier review before replacing {dst}")
        if not dst.exists():
            shutil.copyfile(src,dst)
        assert sha(dst)==shots[shot]["sha256"]
    test=lab/"web-check.json"
    probe=None
    if test.exists():
        data=json.loads(test.read_text("utf8"))
        probe={k:data.get(k) for k in ("checks","errors","issue")}
    qt_test=lab/"desktop-check.json"
    qt_probe=None
    if qt_test.exists():
        data=json.loads(qt_test.read_text("utf8"))
        qt_probe={k:data.get(k) for k in ("checks","resized","initial_rows","after_add","after_remove")}
    save(output/"audit.json",{"batch":batch,**record,**evidence,"source_sha256":source,
                              "screenshots":shots,"web_probe":probe,"desktop_probe":qt_probe})
    print(name,evidence)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("batch")
    parser.add_argument("styles",nargs="+")
    args=parser.parse_args()
    for slug in args.styles:
        if not all(re.fullmatch("[a-z0-9-]+",key) for key in (args.batch,slug)):
            parser.error("Invalid batch or style")
        collect(args.batch,slug)

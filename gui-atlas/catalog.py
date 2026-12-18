"""Build a static, file://-compatible review catalog from audited image sets."""
import argparse
import html
import json
import re
import sys
from common import packages, ROOT, sha, HERE, SHOTS
sys.path.insert(0,str(ROOT/"skills/gui-design/scripts"))
from palette import analyze


def catalog(partial=False):
    reviews=json.loads((HERE/"reviews.json").read_text("utf8"))
    rows=[]
    threads=set()
    for num,name in enumerate(packages(ROOT)[1:],1):
        slug=name.removeprefix("style-")
        if partial and (slug not in reviews or not (HERE/"results"/slug/"audit.json").exists()):
            continue
        folder=HERE/"results"/slug
        audit=json.loads((folder/"audit.json").read_text("utf8"))
        assert audit["thread"] not in threads
        threads.add(audit["thread"])
        assert audit["case"]==slug and set(audit["screenshots"])==set(SHOTS)
        for filename,item in audit["screenshots"].items():
            assert item["sha256"]==sha(folder/f"{filename}.png")
        for brief in (HERE/"briefs").glob("*.md"):
            assert audit["inputs"][brief.name]==sha(brief)
        skill=(ROOT/"skills"/name/"SKILL.md").read_text("utf8")
        title,en=re.search("^# (.+) · (.+)$",skill,re.M).groups()
        verdict,web,desktop,note=reviews[slug]
        assert verdict in ("pass","fix") and all([web,desktop,note])
        if verdict=="pass":
            assert all(v["samples_before_edits"] for v in audit["reads"].values()),slug
            assert all(shot.get("scroll",[0])[0]<=shot["size"][0] for shot in audit["screenshots"].values()),slug
        palette={key:analyze(folder/(key+".png")) for key in SHOTS}
        tuned=(folder/"adjustment.json").exists()
        if tuned:
            diff=json.loads((folder/"adjustment.json").read_text("utf8"))
            for key in ["web","web-small"]:
                img=folder/("tuned-"+key+".png")
                assert sha(img)==diff["screenshots"][key]["sha256"]
                palette["tuned-"+key]=analyze(img)
        rows.append(dict(no=f"{num:02d}",slug=slug,title=html.escape(title),en=html.escape(en),verdict=verdict,palette=palette,tuned=tuned,
                         web=html.escape(web),desktop=html.escape(desktop),note=html.escape(note)))
    if not partial:
        assert len(reviews)==len(rows)==20
    (HERE/"data.js").write_text("window.atlas = "+json.dumps(rows,ensure_ascii=False,indent=2)+";\n",encoding="utf8")
    print(len(rows),"styles,",len(rows)*len(SHOTS),"screenshots,",sum(c["verdict"]=="pass" for c in rows),"passed")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--partial",action="store_true")
    catalog(parser.parse_args().partial)

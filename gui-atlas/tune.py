"""Rebuild selected samples with only explicitly reviewed theme color substitutions."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from common import HERE,LABS,sha,save,SHOTS

CHANGES={
    "swiss":{"#ee3824":"#d42e1b"},
    "bento":{"#647486":"#596a7c"},
    "blueprint":{"#62748e":"#566882","#078363":"#067656"},
    "pixel":{"#148556":"#117349","#c1372c":"#b12d24"},
    "art-nouveau":{"#66766c":"#5c6d63"},
    "memphis":{"#bf392b":"#ab2d21"}
}


def read(path):
    return json.loads(path.read_text("utf8"))


def tune(name,mode):
    colors=CHANGES[name]
    lab=LABS/"v1"/name
    app=lab/"app"
    alternate=lab.parent/("tuned-"+name)
    work=alternate/"app"
    if mode=="build":
        work.mkdir(parents=True,exist_ok=False)
        for src in app.iterdir():
            if src.name!="index.html" and src.suffix not in {".jsx",".css",".mjs",".js",".svg",".woff2"}:
                continue
            if src.is_file() and not src.is_symlink():
                shutil.copyfile(src,work/src.name)
        css=work/"index.css"
        data=css.read_bytes()
        for old,new in colors.items():
            assert data.count(old.encode())==1
            data=data.replace(old.encode(),new.encode())
        css.write_bytes(data)
        subprocess.run(["node","build.mjs"],check=True,cwd=work,timeout=90)
    elif mode=="save":
        dst=HERE/"results"/name
        check=read(alternate/"web-check.json")
        report=read(work/"preview/web.json")
        assert not check.get("issue") and not check["errors"] and len(check["checks"])==9
        assert not report.get("error") and not report.get("errors")
        contrast=read(alternate/"contrast.json")
        assert not contrast["errors"]
        for width in ("1440","1040"):
            assert not contrast[width]["low"] and contrast[width]["count"]>0
        for suffix in ("","-small"):
            key="web"+suffix
            assert report[key]["size"]==list(SHOTS[key])
            assert report[key]["scroll"][0]==SHOTS[key][0]
            src=work/"preview"/(key+".png")
            target=dst/("tuned-"+key+".png")
            shutil.copyfile(src,target)
            report[key]["sha256"]=sha(target)
        raw=(app/"index.css").read_bytes()
        for old,new in colors.items():
            raw=raw.replace(old.encode(),new.encode())
        assert raw==(work/"index.css").read_bytes()
        for f in work.iterdir():
            if f.is_file() and f.name!="index.css":
                assert sha(f)==sha(app/f.name)
        save(dst/"adjustment.json",{"colors":colors,"before":read(lab/"contrast.json"),
                                    "after":contrast,"checks":check["checks"],"screenshots":report,
                                    "index_css_sha256":sha(work/"index.css")})
        print(name,colors)


if __name__=="__main__":
    for name in sys.argv[2:] or CHANGES:
        tune(name,sys.argv[1])

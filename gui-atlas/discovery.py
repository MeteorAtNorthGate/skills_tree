"""Read only the relevant names, origin, enabled state and paths via Codex app-server."""
import argparse
import json
from pathlib import Path
import queue
import shutil
import subprocess
import threading


def inspect(exe, cwd, overrides=()):
    with subprocess.Popen([exe,*overrides,"app-server"],stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,cwd=cwd,
                          creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)) as proc:
        answers=queue.Queue()
        def read():
            try:
                for line in proc.stdout:
                    answers.put(json.loads(line))
            finally:
                answers.put(None)
        worker=threading.Thread(target=read,daemon=True)
        worker.start()
        def send(method,params,seq=None):
            data={"method":method,"params":params}
            if seq:
                data.update(id=seq)
            proc.stdin.write((json.dumps(data)+"\n").encode())
            proc.stdin.flush()
            while seq:
                item=answers.get(timeout=30)
                if item is None or item.get("error"):
                    raise RuntimeError(str(item))
                if item.get("id")==seq:
                    return item["result"]
        try:
            send("initialize",{"clientInfo":{"name":"gui_atlas","title":"GUI Atlas","version":"1.0"}},1)
            send("initialized",{})
            data=send("skills/list",{"cwds":[str(cwd)],"forceReload":True},2)["data"][0]
            return [{key:s.get(key) for key in ["name","enabled","scope","path"]}
                    for s in data["skills"] if s["name"].startswith(("gui-","style-")) or
                    s["name"].split(":")[-1] in ("sites","visualize","sites-remix","skill-creator")]
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            worker.join(timeout=2)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--exe",default=shutil.which("codex.exe"))
    parser.add_argument("--cwd",default=".",type=Path)
    parser.add_argument("--config",action="append",default=[])
    args=parser.parse_args()
    for entry in inspect(args.exe,args.cwd.resolve(),[v for c in args.config for v in ["-c",c]]):
        print(*entry.values())

"""Bundle portable source examples and the original prompts, without logs, secrets or dependencies."""
from zipfile import ZipFile, ZIP_DEFLATED
from common import LABS, HERE, ROOT, packages, sha
from pathlib import Path
import json
import sys
sys.path.insert(0,str(ROOT))
from skilltree.storage import snapshot, digest


def read(file):
    return json.loads(file.read_text("utf8"))


def archive():
    target=HERE/"samples.zip"
    archived={}
    with ZipFile(target,"w",compression=ZIP_DEFLATED,compresslevel=8) as z:
        z.writestr("README.md","""# GUI Atlas 运行样本

每个 examples 子目录是一组独立的 React + Tailwind 与 PyQt6 示例。仅限本地演示。请先检查代码。
需要 Node.js 24、Python 3.13 和 PyQt6。网页依赖由根目录的 package-lock.json 固定。

1. 在解压后的根目录用 npm ci --ignore-scripts 安装网页依赖。
2. 在一个样例目录内执行 node build.mjs --only，然后用 python -m http.server 8000 --bind 127.0.0.1 --directory dist 启动本地静态服务。在浏览器中打开 http://127.0.0.1:8000/ 。
3. 桌面入口为 python main.py。仅需离屏截图时也可执行 python qt.py。

examples 采用图鉴默认展示的版本。经过调色的样例在 originals 下另存会话原始 index.css 与调色记录。
prompts 保存实测注入的原始技能和两道题目。当前推荐使用的技能请看工作区 skills 目录，已经补充测试反馈。
此压缩包不含依赖缓存、会话日志、机器配置、自动生成的离线网页或各会话自行打包的嵌套压缩包。
""")
        for name in ("package.json","package-lock.json"):
            z.write(HERE/name,name)
        for brief in (HERE/"briefs").glob("*.md"):
            z.write(brief,"prompts/"+brief.name)
        for skill in packages(ROOT)[1:]:
            slug=skill.removeprefix("style-")
            result=HERE/"results"/slug
            audit=read(result/"audit.json")
            app=LABS/audit["batch"]/slug/"app"
            for name,h in audit["skills"].items():
                tree=snapshot(app/".agents/skills"/name,clean=True)
                assert digest(tree)==h
                if name in archived:
                    assert archived[name]==h
                    continue
                archived[name]=h
                for rel,data in sorted(tree.items()):
                    z.writestr(f"prompts/{name}/{rel}",data)
            for rel,h in {**audit["source_sha256"],**audit["inputs"]}.items():
                if rel not in {"qt.py","index.html","build.mjs"} and Path(rel).suffix not in {
                     ".py",".css",".mjs",".js",".jsx",".txt",".json",".svg",".csv"}:
                    continue
                if Path(rel).name!=rel:
                    raise ValueError(rel)
                file=app/rel
                assert file.is_file() and not file.is_symlink() and sha(file)==h
                if rel=="index.css" and (result/"adjustment.json").exists():
                    z.write(file,f"originals/{slug}/index.css")
                    z.write(result/"adjustment.json",f"originals/{slug}/adjustment.json")
                    file=LABS/audit["batch"]/("tuned-"+slug)/"app"/rel
                    assert sha(file)==read(result/"adjustment.json")["index_css_sha256"]
                z.write(file,f"examples/{slug}/{rel}")
    with ZipFile(target) as z:
        assert z.testzip() is None
        assert len(set(z.namelist()))==len(z.namelist())
        for name in packages(ROOT)[1:]:
            for file in ("main.py","main.jsx","index.html","build.mjs","qt.py"):
                assert f"examples/{name.removeprefix('style-')}/{file}" in z.namelist()
    print("Verified",target,target.stat().st_size,"bytes")


if __name__=="__main__":
    archive()

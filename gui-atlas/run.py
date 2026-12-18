"""Prepare isolated SkillTree projects and run fresh local Codex CLI sessions."""
import argparse
import concurrent.futures
from datetime import datetime, timezone
import json
import os
import re
import shutil
import subprocess
import sys
import time

from common import HERE, ROOT, LABS, sha, save, experiment_style
sys.path.insert(0, str(ROOT))
from skilltree.library import Layout, index_skill
from skilltree.deploy import plan_deploy
from skilltree.storage import snapshot, digest, validate, copy_to_workspace


def prepare(batch, slug):
    lab = LABS / batch / slug
    app = lab / "app"
    app.mkdir(parents=True, exist_ok=False)
    layout = Layout(lab / "source", app / ".agents", lab / "user")
    manifest = {"case": slug, "skills": {}, "inputs": {}}
    for name in ("gui-design", "style-" + slug):
        folder = ROOT / "skills" / name
        data = snapshot(folder, clean=True)
        validate(data, name)
        copy = copy_to_workspace(layout, index_skill(folder, "local"))
        plan = plan_deploy(layout, index_skill(copy, "local"))
        assert not plan.config_changed and plan.destination == app / ".agents/skills" / name
        plan.apply()
        assert snapshot(plan.destination) == data
        manifest["skills"][name] = digest(data)
    for src in [*sorted((HERE / "briefs").glob("*.md")), *sorted((HERE / "harness").glob("*.*"))]:
        shutil.copyfile(src, app / src.name)
        manifest["inputs"][src.name] = sha(src)
    policy = f"""本次是一个独立的双端实现任务。只在本工作目录工作。不要查阅上级目录、其他项目或会话。不要访问网络、另开代理、安装依赖、使用外部服务、改动系统配置、提交 git 或更改输入文件。
使用 UTF-8 逐个读取 .agents/skills/gui-design/SKILL.md 和 .agents/skills/style-{slug}/SKILL.md，按总则与指定风格完成 web.md 和 desktop.md 的需求。风格已选定，无需再载入其他风格。只用本地代码。PowerShell 输出乱码时可使用 python -X utf8 或 [Console]::OutputEncoding=[Text.UTF8Encoding]::new()。
环境已备好。网页提供只读 index.html，入口 main.jsx 须导入 React、createRoot，挂载 #root。CSS 中 @import "tailwindcss"; 使用 React 19、Tailwind 4 和可选的 lucide-react。命令 node build.mjs 构建并请求本地截图，等待 preview/web.png 和 web-small.png。不要运行开发服务器。
桌面入口 main.py 提供 create_window() 返回 QWidget，导入时不创建 QApplication，在 __main__ 下可独立启动。使用 PyQt6 与标准库。执行 & '{sys.executable}' qt.py 生成 preview/desktop.png 和 desktop-small.png。只使用 offscreen，不启动可见窗口。两个平台分别使用 1440×900 和 1040×720 取景。预览工具和题目为固定文件，请勿修改。源文件与示例数据放在工作目录，可新增文件。
实际运行检查并查看两端截图，按需要修正再拍。若截图程序故障仍须交付可运行代码并说明情况。将最终截图保留在 preview 目录。回复时注明读取的技能、实际检查、截图路径与限制。"""
    (app / "AGENTS.md").write_text(policy, encoding="utf8")
    manifest["inputs"]["AGENTS.md"] = sha(app / "AGENTS.md")
    save(lab / "manifest.json", manifest)


def execute(exe, lab):
    app = lab / "app"
    manifest = json.loads((lab / "manifest.json").read_text(encoding="utf8"))
    assert all(sha(app / file) == h for file,h in manifest["inputs"].items())
    assert all(digest(snapshot(app/".agents/skills"/name)) == h for name,h in manifest["skills"].items())
    assert lab.name == manifest["case"]
    style = experiment_style(manifest)
    prompt = f"""请在当前目录独立实现 web.md 与 desktop.md 两个应用，遵守 AGENTS.md。使用 $gui-design 和 ${style}，先从 .agents/skills 读取两份 SKILL.md。完成应用并提交本地截图。"""
    attempt = 1
    while (lab / f"events-{attempt}.jsonl").exists():
        attempt += 1
    output = lab / f"events-{attempt}.jsonl"
    stderr = lab / f"stderr-{attempt}.txt"
    cmd = [exe, "exec", "--json", "-s", "workspace-write", "--skip-git-repo-check", "-C", str(app), "-"]
    env = os.environ.copy()
    env.update(PYTHONUTF8="1", QT_QPA_PLATFORM="offscreen")
    start = time.monotonic()
    print(datetime.now(timezone.utc), "start", lab.name, attempt, flush=True)
    with output.open("xb") as out, stderr.open("xb") as err:
        proc = subprocess.run(cmd, cwd=app, input=prompt.encode(), env=env, stdout=out, stderr=err)
    result = {"exit": proc.returncode, "seconds": round(time.monotonic()-start, 1), "attempt": attempt}
    for line in output.read_text(encoding="utf8",errors="replace").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event["type"] == "thread.started":
            result["thread"] = event["thread_id"]
        if event["type"] == "turn.completed":
            result["completed"] = True
    result["shots"] = sorted(f.name for f in (app/"preview").glob("*.png"))
    save(lab / "finish.json", result)
    print(lab.name, result, flush=True)
    return not proc.returncode and result.get("completed") and len(result["shots"]) >= 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["prepare","run"])
    parser.add_argument("batch")
    parser.add_argument("styles", nargs="+")
    parser.add_argument("--jobs", type=int, choices=[1,2,3], default=3)
    parser.add_argument("--exe",default=shutil.which("codex.exe"))
    args = parser.parse_args()
    if not all(re.fullmatch("[a-z0-9-]+", name) for name in [args.batch,*args.styles]):
        parser.error("Invalid project name")
    if args.mode == "prepare":
        for slug in args.styles:
            prepare(args.batch, slug)
    else:
        print(subprocess.check_output([args.exe,"--version"]).decode().strip(),flush=True)
        with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
            jobs = [pool.submit(execute,args.exe,LABS/args.batch/name) for name in args.styles]
            sys.exit(0 if all([job.result() for job in jobs]) else 1)

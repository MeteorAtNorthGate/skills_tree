# GUI 对照第二轮 · 指定阅读官方技能

[打开五组离线盲测](official.html)　·　[上一轮三组报告](report.html)

首页显示第一轮基线和两份新增交付，标记 A、B、C 的顺序重新打乱。选择「全部五组」加入两份自定义技能交付。选择「任选两组并排」可以交换左右位置。点击截图放大，用左右键切换样本，用 1、2、3 切换主窗口、日历和窄窗。投票只保留到关闭或刷新页面为止。

## 改动与控制

| 目录 | 条件 | 技能来源 |
| --- | --- | --- |
| [01](results/first/01/) | 第一轮基线 | 有预览脚本，无新增技能 |
| [02](results/first/02/) | 第一轮总则 | gui-first-pass |
| [03](results/first/03/) | 第一轮总则与薄樱 | gui-first-pass 和 gui-sakura-glass |
| [04](results/official/04/) | 第二轮指定先读 visualize | 本机官方插件 1.1.0 |
| [05](results/official/05/) | 第二轮指定先读 sites | 本机官方插件 1.3.0-relay |

两次新运行各用 Codex CLI 0.178.0 的一个新会话和一个独立子代理，不读取以前的样本，不带第一轮自定义技能。沿用 [run.py](run.py) 的协调指令和测试输入。在项目 AGENTS.md 末尾增加一段指令，要求先读相应的官方技能，选择其中适用于 PyQt6 的指导，保持本地交付。技能原文保留在插件目录，未安装任何个人技能，未调用网站发布流程。

实际读取的是本机的 SKILL.md 原文件，不是针对 Qt 改写的版本。每组目录中的 instructions.txt 为实际项目指令，audit.json 记录文件摘要、会话标识、模型和采集条件。运行记录显示两个子代理的第一次工具调用分别读取了指定入口文件。检查每行英文单词与数字，单独统计终端字符转换造成的差异。visualize 的 324 行中有 7 行、sites 的 186 行中有 2 行出现字符差异，包括引号和短横线。正文中的英文单词与数字均匹配。extra_reference_calls 仅表示命令提到的附带参考文件。

首轮三组没有重跑。所有组共用 [brief.txt](brief.txt)、[fixture.py](fixture.py)、[capture.py](capture.py)，允许预览，首轮内可自行修改。采集与首轮共用 [collect.py](collect.py)，不修改交付代码。日历使用程序自己的 open_calendar 接口打开。截图保存原始 PNG，坐标轴内矩形的面积占比仅用于观察空间分配。每组仅有一次运行，无法确定因果关系、稳定胜率或技能的自动发现概率。

## 重跑两组

在 D:\Agents 目录用 PowerShell 执行。使用一个未使用过的批次名。首轮使用 npm 版内附的 Windows 可执行文件。插件升级后需核对 [official.py](official.py) 中的版本。若只验证目录与输入，追加 `--prepare-only`。不带该选项会消耗模型额度。

```powershell
$env:PYTHONUTF8 = '1'
$py = '.\.venv\Scripts\python.exe'
$cli = (Get-ChildItem -LiteralPath (Join-Path (npm root -g) '@openai\codex') -Filter codex.exe -Recurse | Select-Object -First 1).FullName
& $cli --version
& $py gui-bench\official.py --exe $cli --batch official2
```

检查 `.run-tmp/gui-bench/official2/*/app/main.py` 后再用以下命令采集。该步骤会运行两份本地 Python 文件。采集到空目录中，并保留运行时本机插件版本及对应会话日志，以便核验首次读取。

```powershell
& $py gui-bench\official_results.py collect .run-tmp\gui-bench\official2 gui-bench\results\official2
```

[verify_official.py](verify_official.py) 依赖本轮两份源码的控件名。可在 results/official/04 和 05 各目录内用同一个 Python 运行 `../../../verify_official.py`。它检查默认数据、独立勾选、打开和取消日历、键盘换日与数据更新，并输出两种窗口的绘图矩形尺寸。两份交付均通过。

复建本轮报告的命令如下。若改用新批次，需重新测量界面，并参考 [notes.json](results/official/notes.json) 写入对应批次的观察记录。脚本要求五组测试输入与运行环境匹配。

```powershell
& $py gui-bench\official_results.py report gui-bench\results\first gui-bench\results\official gui-bench\official.html
```

# GUI 首轮对照

打开 [report.html](report.html) 可以离线盲看。对照同一个温度查看器的主界面、日历展开和窄窗口。点截图放大，左右键切换样本，数字键切换状态。点「揭晓技能与观察」查看对应条件与运行摘要。浏览器不发送数据，不保存投票。

## 对照条件

| 原始编号 | 项目技能 |
| --- | --- |
| 01 | 默认环境，无新增技能 |
| 02 | [GUI 首轮设计与自查](../skills/gui-first-pass/SKILL.md) |
| 03 | 同一份总则，加 [薄樱留白](../skills/gui-sakura-glass/SKILL.md) |

原始需求在 [brief.txt](brief.txt)。合成数据由 [fixture.py](fixture.py) 生成，6 条曲线各 288 点。同一日期，同一默认选择。每次用独立的 Codex CLI 会话启动一个默认子代理，协调者只负责派发和等待。一次交付内允许子代理自行检查和修改。不同组之间没有追问、打分或转述，不把某组代码或截图交给下一组。所有子代理都收到相同的离屏预览工具与运行提示，这可能提高对照组的自查率。

[run.py](run.py) 使用 SkillTree 的 copy_to_workspace、plan_deploy 和事务校验。每个试验的安装记录都保存在独立工作区，部署目标为该试验的 app/.agents/skills。工作区位于 .run-tmp，SkillTree 扫描时会跳过这里。用户级技能、配置和官方缓存不需要修改。项目指令逐项要求读取技能，从而控制实际暴露。这项测试不测隐式触发率。根目录 skills 里的两个包可继续在 SkillTree 中编辑和注入。薄樱风格按需选择。

首轮记录保存在 [results/first](results/first/)。每组有首轮源码、输入、实际指令和技能快照，以及 audit.json 和未经修图的 Qt 截图。audit 中的 listed 表示技能名出现在开发者上下文，body_seen 表示日志中的工具返回包含技能正文前后两个片段，images_seen 是交付前日志里出现的图片数，包含重复预览，不能直接视为质量得分。会话原始日志不打包。耗时和推理开销不参与评分。

## 重跑

以下命令在 SkillTree 根目录的 PowerShell 运行。指定已有的 Python 环境和目标 CLI。首轮选用 npm 版 0.178.0，未覆盖用户默认模型和推理等级。新运行会消耗账号的模型额度。每次使用新的批次名。

```powershell
$env:PYTHONUTF8 = '1'
$python = '.\.venv\Scripts\python.exe'
$cli = (Get-Command codex.exe).Source
& $cli --version
& $python gui-bench\run.py --batch round2 --exe $cli
```

若只想验证注入流程，使用 `--prepare-only` 和不同批次名。运行结束后先检查 `.run-tmp/gui-bench/round2/*/app/main.py`，再执行下列命令。collect 会用本地 Python 实际运行提交的代码。收集程序不修复输出，运行失败、缺少交付、输入被改动、日历无变化会报错。重新收集应指定空的新目录。

```powershell
& $python gui-bench\collect.py .run-tmp\gui-bench\round2 gui-bench\results\round2
& $python gui-bench\report.py gui-bench\results\round2 gui-bench\round2.html
```

采集使用 1920 × 1080 离屏桌面、96 DPI、100% 缩放，避免 Qt 默认 800 像素屏幕挤动右侧弹窗。普通窗口为 1180 × 760，窄窗口为 960 × 660。截屏调用交付代码的 open_calendar，并把独立的 Qt 顶层弹窗按实际坐标绘入窗口。界面边界之外的系统阴影和窗口管理器行为不在评估范围内。可仿照首轮的 notes.json 为新报告填写观察，report.py 会校验截图、源码和输入摘要。

verify_first.py 依赖第一批三份源码的实际属性名，仅用于首轮。可以在 results/first/01、02、03 各目录中用同一个 Python 执行 `../../../verify_first.py`。各组只有一次采样，不能据此断言固定的胜率或跨框架泛化效果。

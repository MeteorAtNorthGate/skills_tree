# GUI 版式图鉴

[20 页 PDF](review.pdf) 每页一种风格、两种应用和两档尺寸。[总览长图](overview.png) 展示 40 张大窗口截图。[样例源码包](samples.zip) 含两道题、实际注入的技能快照、40 个应用的源码与示例数据。无需联网即可查看图鉴。运行源码需另备依赖。

## 本轮结果

20 个独立会话均在首次写入项目前读到了总则和对应风格。每个会话可自行修改、重拍。14 套在独立会话交付时通过复核，另有 6 套网页在副本内小幅调色后通过。调色只替换 index.css 的下列主题色，原有功能、布局和 PyQt 输出保持不变。选择“调色后通过”并点击“看原始版”即可查看保留的 12 张截图。不同拍摄时间的模拟值会波动。

| 风格 | 复查位置 | 色值修改 |
| --- | --- | --- |
| 瑞士国际主义 | 红色栏目编号 | #ee3824 → #d42e1b |
| 便当盒网格 | 事件筛选非选中标签 | #647486 → #596a7c |
| 工程蓝图 | 选中行和表头小字 | #62748e → #566882，#078363 → #067656 |
| 像素图形 | 在线与告警标签 | #148556 → #117349，#c1372c → #b12d24 |
| 新艺术 | 事件表头 | #66766c → #5c6d63 |
| 孟菲斯 | 告警标签 | #bf392b → #ab2d21 |

按普通文字至少 4.5∶1 的目标检查网页上能识别背景的文字。上表调整后，两档窗口的这些采样点均通过。绝对定位插画可能遮住祖先元素的纯色底，低多边形页眉就需要对照实际山景判断。抽查没有覆盖每一个像素或所有交互状态。调色前后的采样和摘要见各组的 adjustment.json。

全部 20 套均复测过网页停止、取消、启动、重连、曲线项与时间范围切换、事件筛选。桌面将重复次数从 30 改为 31，总厚度由 585 变为 604.5 nm，保存并重开 JSON 恢复 31 次，增删层使行数从 6 到 7 再回到 6。测试针对模拟应用。观察到的窄窗图例、倍率、键盘焦点和色彩问题已经反馈到总则及其工具。独立会话的原始版本保存在源码包中。

## 使用图鉴

双击 [report.html](report.html) 在本地查看。页面只引用相邻的 data.js 和 results 下的截图，离线可用。左列为 Cathode Hub，右列为 SLbench。点击截图后，左右键换风格，上下键换平台，空格切换原尺寸，Esc 关闭。勾选两套可并排查看同一平台。盲看会隐藏风格名和评语，编号仍按索引排序。

“标记改进”和批注使用当前浏览器的本地存储。浏览器可能隔离或拒绝 file:// 页面的存储，请用“导出意见”保存为 JSON。取色可展开查看，模糊色块展示空间分布，相近色面积来自未模糊的截图。强调色候选可能取到告警或图标。

## 技能与安装

- [总则](../skills/gui-design/SKILL.md) 先做功能，检查真实渲染，仅在必要时调整基调、框架、主题变量与组件。对风格没有判断时任选一个。已有项目尊重用户指定的技术栈和视觉约束。
- [20 套风格索引](../skills/gui-design/references/styles.md) 与[调研笔记](RESEARCH.md)分别用于运行时选择和追溯设计来源。每套位于独立的 `skills/style-*` 目录，按 F5 可在 SkillTree 中刷新。
- [配色工具](../skills/gui-design/references/color.md) 包含色轮候选、文字对比和图像分区。只有图像分析需要 Pillow。

安装后，Codex 主目录的 `AGENTS.md` 提示模型先查阅 `gui-design`。它是本组唯一参与自动选择的技能。每个风格的 `agents/openai.yaml` 将 `policy.allow_implicit_invocation` 设为 `false`，总则按索引读取选中的风格文件。手动输入 `$style-glass` 仍可指定毛玻璃，输入 `$gui-design` 可直接指定总则。点名风格时保留用户的选择。普通界面任务无需写出技能名。

在 D:\Agents 中用项目自带的 Python 执行以下命令。默认 preview 只预览。apply 用 SkillTree 逐个建立个人副本及注入记录，并在 `AGENTS.md` 中管理一段 GUI 指引。如果存在生效的全局 `AGENTS.override.md`，它会优先于同级 `AGENTS.md`。安装器还会按当前缓存路径更新 sites 和 visualize 两个入口的禁用项，保留 sites-remix、插件、工具、发布服务和缓存原文。新会话才会重新发现技能。插件版本更新可能改变路径，届时可再次预览。远端客户端可能采用独立的插件选择规则。已有同名个人副本若未由本工具托管，安装会停止。

```powershell
.\.venv\Scripts\python.exe gui-atlas/install.py preview
.\.venv\Scripts\python.exe gui-atlas/install.py apply
.\.venv\Scripts\python.exe gui-atlas/discovery.py
.\.venv\Scripts\python.exe gui-atlas/install.py preview-undo
.\.venv\Scripts\python.exe gui-atlas/install.py undo
```

上面是独立操作，最后两条用于预览和执行整组撤回。不要把五条作为连续安装步骤。撤回会移除托管的技能、GUI 指引和插件规则，保留指引以外的内容。单个技能日常更新可以继续在 SkillTree 内注入。保留 .skilltree 中的记录以便撤回。每个包由 SkillTree 独立校验并替换，整组没有跨包事务。遇到外部修改时先检查差异。

从旧版升级时，安装器先核验本工作区的注入记录和文件摘要，安装新名称，再撤回已改名的受管 `gui-*` 风格副本。旧副本保存在 `.skilltree/history`。历史实验记录和源码包保留实测时使用的技能名和摘要。图鉴里的风格链接与新导出的批注使用 `style-*`，已有批注仍按原来的风格标识（如 `glass`）读取。

## 两道题与检查范围

从两个项目的 README 提炼了[网页题](briefs/web.md)和[桌面题](briefs/desktop.md)，不规定配色、布局、材质或图标。选择有代表性的操作子集，使用模拟采集和演示衍射，不接硬件，不改变原项目，不验收真实物理精度。网页端六设备和异常对象相同。桌面端统一六层、19.5 nm 周期和 30 次重复。网页初始选中项、生成数据、模拟时刻、In 组分及扫描参数由每个会话独立决定，允许有差异。

每款由一个新的本机 Codex CLI 会话完成两个程序。使用项目级 .agents/skills，按 SkillTree 的复制、注入和摘要校验流程放入总则及一个风格包。会话收到明确的读取指令。实验测量显式使用的效果，不测自动命中率。各组不共享应用代码、视觉反馈或历史对话。网页入口、截图程序、工具依赖和两份题目一致。网页用 Chromium 内核的 Chrome 无头运行构建产物，桌面用 PyQt6 的 offscreen 平台截取窗口客户区。取景尺寸为 1440×900 和 1040×720。演示应用内的时刻可能随重新拍摄而变化。

每套结果目录的 audit.json 包含线程标识、输入及实验版本的技能摘要、源码摘要、截图校验值和检查记录。reads 统计首次文件改写前在命令输出中识别到的正文片段，image_views 记录会话中的看图调用次数。它们用于核查过程，不用于评价美观。web_probe 和 desktop_probe 只记录通用交互脚本实际识别和执行的步骤。自绘、不同命名和控件类型可能使通用脚本无法识别部分功能，需结合样例单测和实际渲染判断。页面中的检查通过表示两端的主要流程、阅读层次、所选风格和两个取景尺寸通过本轮评审。没有声称全量可访问性认证或完整功能回归。

原始隔离工作区在 `.run-tmp/gui-atlas/v1/<风格英文名>/app`，包含实现源码、额外预览以及注入当时的技能。避免把会话原始日志和个人配置打包分发。工作区中的总则和风格文件可在实验后继续迭代，摘要以各组实际加载的版本为准。

## 复现一组

以下例子从仓库根目录运行。需要 Windows、本地 Chrome、Node.js、已登录的 Codex CLI、项目虚拟环境，以及可用 Pillow 的 Python。run 子命令会发起新模型会话，消耗相应额度。用新的批次名避免覆盖旧记录。建议使用尚未安装其他 GUI 技能的独立环境。

```powershell
npm.cmd ci --prefix gui-atlas --ignore-scripts --no-audit --no-fund
New-Item -ItemType Directory -Force .run-tmp/gui-atlas
Copy-Item gui-atlas/package*.json .run-tmp/gui-atlas
npm.cmd ci --prefix .run-tmp/gui-atlas --ignore-scripts --no-audit --no-fund
.\.venv\Scripts\python.exe gui-atlas/run.py prepare trial swiss
node gui-atlas/render.mjs trial
```

渲染器只读取这一批的 dist 静态文件，并拦截外部请求。它在前台等待。另一个终端执行以下步骤，先检查生成的源码再运行其中的 Python。

```powershell
.\.venv\Scripts\python.exe gui-atlas/run.py run trial swiss
node gui-atlas/web-check.mjs trial swiss
.\.venv\Scripts\python.exe gui-atlas/desktop-check.py trial swiss
.\.venv\Scripts\python.exe gui-atlas/sheet.py trial swiss
New-Item -ItemType File .run-tmp/gui-atlas/trial/stop
```

通过 run.py 的 --exe 选项可指定本机 Codex 可执行文件。检查脚本针对本轮约定的两道题。collect.py 只接受完整输入、同一会话产出的标准截图和有效尺寸，已有不同截图时会停止，以保留旧评审。更新 reviews.json 后再运行 catalog.py，最后用 proof.mjs 检查离线页面及导出物。

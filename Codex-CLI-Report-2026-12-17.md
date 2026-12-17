# Codex CLI 环境与更新方式核查报告

检查日期为 2026 年 12 月 17 日。本文汇总同一会话中的本机检查和官方资料核查，版本与路径均以检查时为准。

## 结论

- **当前会话使用 npm 版 0.178.0。** 本机还装有独立版 0.154.0。在当前 PowerShell 中，`codex` 和 `codex.exe` 指向不同版本。
- **未发现 OpenAI 宣布弃用 npm 或要求现有用户迁移。** 官方安装指南优先展示独立安装器，仍列出 npm。检查时 npm 的 `latest` 为 0.178.0，与本机 npm 版一致。
- **两套程序共用用户数据。** 正常更新通常保留全局配置、个人技能和历史会话。内置技能和插件缓存可能被重建，直接修改这些文件有丢失风险。
- **本机建议**　可以继续使用 npm。若经常用 NVM 切换 Node.js 版本，长期建议统一使用独立版，以减少命令入口冲突。该建议来自本机环境，OpenAI 没有要求迁移。

## 1. 本机会话与程序入口

| 检查项 | 实测结果 |
| --- | --- |
| 工作目录 | `C:\Users\ZhengYanxiao` |
| Shell | Windows PowerShell 5.1 |
| 当前会话 | `CODEX_MANAGED_BY_NPM=1`，`CODEX_VERSION=0.178.0` |
| Node.js | v24.16.0，使用 NVM for Windows |
| Codex 用户目录 | 未设置 `CODEX_HOME`，默认使用 `C:\Users\ZhengYanxiao\.codex` |
| 配置文件中的模型与推理强度 | `gpt-6.3-astra`、`high`，实际会话可有覆盖项 |
| 当前沙箱模式 | `workspace-write`，配置文件中 `[windows]` 的 `sandbox` 为 `unelevated` |

| 命令 | 版本 | PowerShell 解析到的入口 |
| --- | --- | --- |
| `codex` | 0.178.0 | `C:\nvm4w\nodejs\codex.ps1` |
| `codex.exe` | 0.154.0 | `%LOCALAPPDATA%\Programs\OpenAI\Codex\bin\codex.exe` |

npm 包实际位于 `%LOCALAPPDATA%\nvm\v24.16.0\node_modules\@openai\codex`。当前 `C:\nvm4w\nodejs` 指向该 Node.js 版本目录，切换 NVM 版本后全局包可能随之变化。

独立版的 `bin` 目录通过目录联接指向 `%USERPROFILE%\.codex\packages\standalone\current\bin`。其中 `current` 指向 `releases\0.154.0-x86_64-pc-windows-msvc`。另有独立管理的后台服务 `packages\app-server-daemon`，检查时为 0.178.0。

## 2. 全局配置与 Skills

以下路径中的 `%USERPROFILE%` 在本机为 `C:\Users\ZhengYanxiao`。在 PowerShell 中可用 `$HOME` 表示该目录。

| 用途 | 路径 | 本机情况 |
| --- | --- | --- |
| 全局用户配置 | `%USERPROFILE%\.codex\config.toml` | 已存在，供两个安装版本共用 |
| 全局个人指令 | `%USERPROFILE%\.codex\AGENTS.md` | 检查时未发现 |
| 个人技能 | `%USERPROFILE%\.agents\skills\` | 官方文档列出的用户级位置，尚未创建 |
| 内置 skill-installer 的默认安装位置 | `%USERPROFILE%\.codex\skills\` | 目前只有 `.system`，未发现额外个人技能 |
| 官方内置技能 | `%USERPROFILE%\.codex\skills\.system\` | 由 Codex 管理 |
| 插件技能缓存 | `%USERPROFILE%\.codex\plugins\cache\openai-curated-remote\` | 包含 pages、sites、visualize 等插件的版本目录 |
| 项目配置 | `<项目目录>\.codex\config.toml` | 受信任项目可覆盖部分用户级默认值 |
| 项目技能 | `<项目目录>\.agents\skills\` | 随项目管理 |

检查时，内置技能目录中有 7 个文件夹，分别为 `create-statusline`、`imagegen`、`match-settings-to-the-task`、`openai-docs`、`review-agent`、`skill-creator` 和 `skill-installer`。磁盘上存在的技能与某次会话实际启用的技能可能不同。

建议把手写技能放在 `%USERPROFILE%\.agents\skills\<技能名>\SKILL.md`。需要定制内置技能时，将其复制到个人目录并换用独立的技能名称，避免与官方技能重名。

参考 [OpenAI 配置说明](https://learn.chatgpt.com/docs/config-file/config-basic) 和 [Skills 目录说明](https://learn.chatgpt.com/docs/build-skills)。

## 3. 更新时哪些内容会变化

下表适用于正常执行官方 npm 安装命令或 Windows 官方 PowerShell 安装脚本，未包含手动删除用户目录、第三方重装脚本或更改 `CODEX_HOME` 的情况。

| 文件或目录 | npm 更新 | PowerShell 独立版更新 |
| --- | --- | --- |
| `.codex\config.toml`、`.codex\AGENTS.md` | 通常保留 | 通常保留 |
| `.codex\auth.json`、`sessions\`、`history.jsonl` | 通常保留 | 通常保留 |
| `.agents\skills\` 和 `.codex\skills\` 下的个人技能 | 通常保留 | 通常保留 |
| 项目内的配置、指令和技能 | 通常保留 | 通常保留 |
| `.codex\skills\.system\` | 启动时可能重建 | 启动时可能重建 |
| `.codex\plugins\cache\`、`models_cache.json` | 运行时可能刷新 | 运行时可能刷新 |
| `.codex\*.sqlite` 状态和记忆数据库 | 新版运行时可能迁移 | 新版运行时可能迁移 |
| npm 包、平台依赖及命令入口 | 在当前 npm 全局位置更新 | 检测到冲突时可能询问是否卸载 npm 版 |
| `.codex\packages\standalone\` | 通常不动 | 安装新发布版本并切换目录联接 |
| 用户 PATH | 通常不变 | 可能添加或调整独立版入口 |

**内置技能的覆盖条件**　Codex 0.178.0 会将内嵌技能的指纹与 `.system\.codex-system-skills.marker` 比对。标记匹配时跳过安装。标记缺失或不匹配时，程序可删除整个 `.system` 目录并重新写入内置内容。两套版本共用目录，交替启动时也可能触发刷新。详见 [0.178.0 对应源码](https://github.com/openai/codex/blob/rust-v0.178.0/codex-rs/skills/src/lib.rs#L736-L785)。

**保留范围**　上述判断依据本机目录、安装脚本和源码。没有实际执行升级或回滚测试。安装程序通常不清空个人文件，运行中的 Codex 仍可更新配置、登录状态和数据库。请勿将 `auth.json`、会话记录或含凭据的配置文件公开分享。

## 4. 官方对 npm 安装方式的态度

| 核查来源 | 检查时看到的内容 |
| --- | --- |
| [OpenAI Codex README](https://github.com/openai/codex#installing-and-running-codex-cli) | 先介绍独立安装器，接着列出 npm 和 Homebrew |
| [OpenAI Windows 部署指南](https://learn.chatgpt.com/docs/enterprise/windows-deployment) | 同时说明 PowerShell 与 npm 的部署和更新步骤，提醒检查命令入口冲突 |
| [OpenAI 更新日志](https://learn.chatgpt.com/docs/changelog) | Codex CLI 0.178.0 条目仍给出 npm 安装命令 |
| [npm Registry 的 latest 元数据](https://registry.npmjs.org/@openai/codex/latest) | 当时返回 0.178.0，未见 `deprecated` 字段，仍提供 Windows 平台依赖 |
| [官方 Windows 安装脚本](https://releases.openai.com/codex/install.ps1) | 管理发布目录、目录联接和 PATH，未发现直接覆盖 `config.toml` 或个人技能的操作 |

上述证据支持继续使用 npm。文档展示顺序不能证明未来的弃用计划。在线安装脚本、更新日志和 `latest` 元数据会随时间变化。

## 5. 复查与更新命令

先用下列命令核对当前终端解析出的路径和版本。

```powershell
Get-Command codex, codex.exe -All
where.exe codex
codex --version
codex.exe --version
npm root -g
```

需要更新时，根据保留的安装方式选择相应命令。以下命令仅供参考，本次未执行。

### 使用 npm

```powershell
npm install -g @openai/codex@latest
```

该命令作用于当前 Node.js 环境的全局安装位置。参见 [npm 全局安装目录说明](https://docs.npmjs.com/cli/v11/configuring-npm/folders/)。

### 使用 Windows 独立安装器

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://chatgpt.com/codex/install.ps1 | iex"
```

在本机 Windows PowerShell 5.1 中，`curl` 是 `Invoke-WebRequest` 的别名，`curl.exe` 才是原生 curl。更新行为取决于下载并执行的安装脚本。官方 Windows 命令使用 `irm` 下载脚本并立即执行。

若决定迁移，建议先保留 npm 版并更新独立版。用下面的完整路径验证独立版可正常运行，再决定是否移除 npm 版。最后重新打开 PowerShell，复查 `Get-Command codex -All` 和 `codex --version`，确认默认命令已指向预期版本。

```powershell
& "$env:LOCALAPPDATA\Programs\OpenAI\Codex\bin\codex.exe" --version
```

本次检查未执行升级、卸载、配置迁移或 PATH 调整。

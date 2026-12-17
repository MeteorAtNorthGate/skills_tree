---
name: inspect-python-env
description: 在 Windows 上排查 Python、pip 与项目虚拟环境错位，定位装过包却无法导入的原因。
---

# 检查 Python 环境

先确定用户运行出错命令时用的终端、目录和解释器。检查期间保留现有环境。

## 采集线索

在出错的终端里运行 `Get-Command python, pip -All`，记录命令实际指向的路径。
用同一解释器运行 [环境探针](scripts/probe.py)，确认版本、虚拟环境和模块搜索路径。

## 按现象排查

### 安装成功，导入失败

先对比 `python -m pip --version` 和 `pip --version`。
两条命令指向不同目录时，阅读 [解释器与 pip](references/interpreters.md)。

### 只有编辑器里报错

如果同一项目在终端里正常，按 [虚拟环境检查表](references/venv.md) 对照编辑器路径。

## 返回结果

列出实际路径、预期路径和最小修复步骤。用户只要求诊断时，给出验证命令即可。

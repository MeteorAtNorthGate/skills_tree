# 项目虚拟环境

## 确认运行入口

在编辑器的运行配置里输出 `sys.executable`。集成终端和调试器可能使用不同的 Python。

## 绕过激活脚本

在项目根目录直接执行以下命令，确认项目解释器指向的 pip。

```powershell
& .\.venv\Scripts\python.exe -m pip --version
```

若解释器路径正确但仍然导入失败，检查项目内是否存在与第三方包同名的文件。

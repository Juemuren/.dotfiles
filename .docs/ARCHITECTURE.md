# 架构

本文讨论仓库的整体架构。各部分的详细规范拆分为独立文档

- 自动化脚本：[AUTOMATION.md](AUTOMATION.md)
- 日用脚本：[DAILY-SCRIPTS.md](DAILY-SCRIPTS.md)
- 映射配置：[PATH-MAPPINGS.md](PATH-MAPPINGS.md)

## 目录结构

在根目录中

```txt
.
├── .docs             # 跨模块共用的文档
├── .scripts          # 跨模块共用的自动化脚本
├── app               # 各模块的目录
├── mise.local.toml   # 启用的模块
├── mise.toml         # 各模块顶层目录的映射
└── Justfile          # 编排命令
```

在每个模块的目录中

```txt
app
├── automation        # 自动化脚本
├── scripts           # 日用脚本
├── mod.just          # 自动化脚本入口
├── mise.local.toml   # 变量或机器相关的映射
├── mise.windows.toml # Windows 专有的映射
├── mise.linux.toml   # Linux 专有的映射
└── mise.toml         # 跨系统共用的映射
```

## 相关文档

- 仓库架构与目录结构：本文
- 自动化脚本的目录结构、入口规范和行为规范：[AUTOMATION.md](AUTOMATION.md)
- 日用脚本的目录结构和命名规范：[DAILY-SCRIPTS.md](DAILY-SCRIPTS.md)
- 映射配置的目录结构、文件职责和编写规范：[PATH-MAPPINGS.md](PATH-MAPPINGS.md)
- 机器初始化流程：[BOOTSTRAP.md](BOOTSTRAP.md)
- 待办事项：[TODO.md](TODO.md)

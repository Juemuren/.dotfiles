# 架构

本文讨论仓库的整体架构，各部分的详细规范拆分为独立文档：

- 脚本规范：[SCRIPTS.md](SCRIPTS.md)
- 自动化脚本：[AUTO-SCRIPTS.md](AUTO-SCRIPTS.md)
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

## 模块内聚

- 每个模块的脚本、配置和映射都放在该模块目录内，模块应当尽量自包含。例如模块自身的 `pyproject.toml` 应放在模块目录内，而不是仓库根目录
- 只有当内容确实被多个模块共用时，才放到仓库级目录，是否跨模块复用也是从模块迁出或迁回模块的判断标准。例如跨模块共用的脚本放在 `.scripts`，跨模块共用的文档放在 `.docs`

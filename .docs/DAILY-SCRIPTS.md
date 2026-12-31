# 日用脚本

日用脚本是供日常直接调用的命令脚本。

脚本的编写规范见 [SCRIPTS.md](SCRIPTS.md)。

## 目录结构

各模块的日用脚本保存在该模块的 `scripts` 下，通过 `mise.toml` 平铺映射到 `~/.local/bin`；`scripts` 下使用子目录时，需要额外增加对应的映射。

由于所有模块共享同一个目标目录，因此脚本文件名必须在整个仓库内不能重复。文件名的比较标准为

- 不区分大小写
- 不包含扩展名

```txt
.
├── app-1
│   └── scripts
│       ├── scripts-1.sh
│       ├── scripts-2.py
│       └── scripts-3.ps1
└── app-2
    └── scripts
        ├── scripts-4.sh
        ├── scripts-5.py
        └── scripts-6.ps1
```

## 命名规范

- 除 `bash` / `pwsh` 模块外的所有非交互式日用脚本按 `<module>-<action>[-<object>].<ext>` 命名，交互式脚本按 `i<module>[-<action>].<ext>` 命名
- `bash` 模块脚本，通用操作按 `<action>-<object>` 命名，工具包装脚本按 `<tool>-<action>` 命名，交互式工具包装脚本按 `i<tool>[-<action>].<ext>` 命名
- `pwsh` 模块脚本，按 `<Verb>-<Noun>.ps1` 命名

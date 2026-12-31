# 映射配置

## 目录结构

映射配置包含每个模块中的 `mise.toml` / `mise.windows.toml` / `mise.linux.toml` / `mise.local.toml` 文件。

映射配置的目录结构为

```txt
app
├── mise.local.toml    # 变量或机器相关的映射
├── mise.windows.toml  # Windows 专有的映射
├── mise.linux.toml    # Linux 专有的映射
└── mise.toml          # 跨系统共用的映射
```

## 文件职责

- 如果不同系统使用同一个源路径，那么映射写在 `mise.toml` 中。

  如果不同系统的目标路径不同，那么通过 `variants.os` / `variants.target` 进行区分

  ```toml
  [dotfiles.neovim]
  source = "nvim"
  mode = "symlink"
  variants = [
    { os = "windows", target = "~/AppData/Local/nvim" },
    { os = "linux", target = "~/.config/nvim" },
  ]
  ```

  如果不同系统的目标路径相同，那么通过 `variants.default = true` 表示

  ```toml
  [dotfiles.bash-scripts]
  source = "scripts/*.sh"
  mode = "symlink"
  variants = [
    { default = true, target = "~/.local/bin/*.sh" },
  ]
  ```

  或者直接把键名作为目标路径

  ```toml
  [dotfiles]
  "~/.atuin/config.toml" = { source = "config.toml", mode = "symlink" }
  ```

- 如果不同系统使用不同的源路径，那么映射写在 `mise.windows.toml` / `mise.linux.toml` 中

  ```toml
  # mise.windows.toml
  [dotfiles]
  "~/.codex/config.toml" = { source = "windows/config.toml", mode = "template" }
  "~/.codex/AGENTS.md" = { source = "windows/AGENTS.md", mode = "symlink" }
  # mise.linux.toml
  [dotfiles]
  "~/.codex/config.toml" = { source = "linux/config.toml", mode = "template" }
  "~/.codex/AGENTS.md" = { source = "linux/AGENTS.md", mode = "symlink" }
  ```

- 如果在系统相同的情况下不同机器仍然需要不同的目标路径，那么映射写在 `mise.local.toml` 中

  ```toml
  [dotfiles."~/AppData/Roaming/Code/User/profiles/114514/settings.json"]
  source = "profiles/web/settings.jsonc"
  mode = "symlink"
  ```

  如果目标路径可以从本机状态获取，那么由模块的 `generate-path-mappings` 命令生成这些映射

## 编写规范

### 通配符

- 源路径使用明确的文件模式，源和目标的通配符一一对应，并显式保留扩展名，不使用 `scripts/*` 这类裸通配

  ```toml
  [dotfiles.bash-scripts]
  source = "scripts/*.sh"
  mode = "symlink"
  variants = [
    { default = true, target = "~/.local/bin/*.sh" },
  ]
  ```

- 同一目录包含多个扩展名时按扩展名拆分成多个条目

  ```toml
  [dotfiles.codex-scripts-py]
  source = "scripts/*.py"
  mode = "symlink"
  variants = [
    { default = true, target = "~/.local/bin/*.py" },
  ]

  [dotfiles.codex-scripts-sh]
  source = "scripts/*.sh"
  mode = "symlink"
  variants = [
    { default = true, target = "~/.local/bin/*.sh" },
  ]
  ```

### 共享目标目录

多个条目映射到同一目标目录时，使用按文件匹配的通配符分别映射，不要用目录级映射接管整个目标目录

```toml
[dotfiles.bash-scripts]
source = "scripts/*.sh"
mode = "symlink"
variants = [
  { default = true, target = "~/.local/bin/*.sh" },
]

[dotfiles.codex-scripts-py]
source = "scripts/*.py"
mode = "symlink"
variants = [
  { default = true, target = "~/.local/bin/*.py" },
]
```

### 区分共用源路径和专用源路径

请按照如下方式区分不同系统是否使用相同的源路径

- 如果文件名或目录名包含 `windows` / `linux`，那么这是各系统专用的源路径
- 如果文件名或目录名不含 `windows` / `linux`，那么这是跨系统共用的源路径

```txt
codex
├── rules
│   └── git.rules     # 跨系统共用的源路径
└── windows
    └── config.toml   # Windows 专用的源路径
```

### 区分子目录链接和逐文件链接

请注意区分 `* + symlink` 和 `symlink-each` 这两种目录遍历方式

- `* + symlink` 只展开一层，不会对子目录继续递归，而是对整个子目录创建符号链接

  ```toml
  [dotfiles]
  "~/.agents/skills/*" = { source = "skills/*", mode = "symlink" }
  ```

- `symlink-each` 会进行深度遍历，对每个最底部的文件创建符号链接

  ```toml
  [dotfiles.fastfetch-logos]
  source = "logos"
  mode = "symlink-each"
  variants = [
    { default = true, target = "~/.local/share/fastfetch/logos" },
  ]
  ```

优先选择 `* + symlink` 作为目录遍历方式

- 如果子目录由仓库完整接管，那么使用子目录链接，即 `* + symlink`
- 如果目标目录需要合并来自多个源路径的映射，或者各个层级都可能混放非本仓库管理的文件，那么使用逐文件链接，即 `symlink-each`

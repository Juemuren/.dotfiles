# 脚本规范

本文是脚本的通用编写规范，适用于所有脚本。对于各类脚本，更具体的规范见

- 自动化脚本 [AUTO-SCRIPTS.md](AUTO-SCRIPTS.md)
- 日用脚本 [DAILY-SCRIPTS.md](DAILY-SCRIPTS.md)

## 语言选择

- 跨平台共用的脚本优先用 Python 编写，避免同一份逻辑在 `*.sh` 和 `*.ps1` 里重复实现
- 仅在单一平台使用的脚本，或依赖平台特性的简单脚本，可以沿用该平台的原生脚本语言（`*.sh` / `*.ps1`）

## 通用规范

- 脚本用途写在顶部说明中，不能只通过文件名表达
- 不要在代码和帮助文本中硬编码脚本名，需要显示脚本名时取实际调用名
- 提供使用帮助，给出用法和示例；示例中的命令名同样取实际调用名，无法展开变量的静态帮助文本例外
- 成功返回 `0`，失败返回非 `0`，错误信息输出到标准错误
- 通过 `just checks::<language>::lint` / `just checks::<language>::fmt` 检查，并保持通过
- 需要读取脚本自身相关文件时，基于脚本所在位置解析路径，不依赖调用时的工作目录
- 多个脚本共用的逻辑优先抽成模块内的库，脚本直接引用库；同一模块 `scripts` 目录内的脚本也允许互相调用

## Shell

- 首行填写 `shebang`，优先使用 `#!/bin/sh` 以兼容 POSIX sh，需要 bash 特性时才使用 `#!/bin/bash`；把可执行位 `100755` 提交到仓库，使脚本部署后可以直接执行
- `shebang` 后填写用途注释和 `set -eu`
- 取实际调用名使用 `$(basename "$0")`
- 通过 `-h` / `--help` 提供用法和示例
- 公共逻辑放在模块内的公共脚本中，通过 `.` 引入，路径基于 `$(dirname "$0")` 解析
- 由 `shellcheck` 进行静态检查，由 `shfmt` 进行格式化

## PowerShell

- 首行用 `#Requires -Version` 声明脚本所需的最低 PowerShell 版本，未用到更高版本特性时写 `7.0`；只在使用场景要求必须兼容旧版时（比如自举脚本）才降低；依赖模块时追加 `#Requires -Modules <Module>`
- 使用 comment-based help（`.SYNOPSIS` / `.DESCRIPTION` / `.PARAMETER` / `.EXAMPLE`）说明用途、参数和示例，同时作为帮助信息
- comment-based help 是静态注释，无法展开 `$MyInvocation`，因此 `.EXAMPLE` 中允许直接写脚本文件名
- 运行时代码中需要显示脚本名时使用 `$MyInvocation.MyCommand.Name`
- 公共逻辑放在模块内的公共脚本中，通过 `. "$PSScriptRoot/..."` dot-source 引入
- 由 PSScriptAnalyzer 进行静态检查和格式化

## Python

- 首行为 `#!/usr/bin/env python3`；需要第三方依赖时使用 `#!/usr/bin/env -S uv run --script`，并通过 PEP 723 内联元数据声明 `requires-python` 和 `dependencies`；把可执行位 `100755` 提交到仓库，使脚本部署后可以直接执行
- `shebang` 之后写模块 `docstring`，一句话说明脚本用途
- 取实际调用名使用 `Path(sys.argv[0]).name`，通过 `argparse` 生成帮助和示例
- 共享代码放在模块内的子目录中（例如 `scripts/lib/`），作为包（包含 `__init__.py`）通过 `Path(__file__).resolve()` 定位后导入
- 包内的 `__init__.py` 使用模块 `docstring` 一句话说明该包的用途
- 写类型标注，由 `ruff check` / `ruff format` 进行静态检查和格式化，由 `ty check` 进行类型检查

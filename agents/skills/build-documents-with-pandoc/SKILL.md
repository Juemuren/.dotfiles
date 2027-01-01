---
name: build-documents-with-pandoc
description: 使用 Pandoc 将 Markdown 转为排版良好的 PDF，并提供可复用的版式模板。当需要生成或调整 Markdown 转 PDF、设置中文字体与代码块排版时使用；不要用于批量格式转换、电子书处理或复杂书籍排版。
---

# 用 Pandoc 生成文档

## 选择 PDF 引擎

按以下优先顺序选择引擎，并尊重用户指定或项目已有配置：

- **Typst**（默认，优先级最高）：`--pdf-engine=typst`。本机已装 typst（验证环境 pandoc 3.15 / typst 0.15.1），开箱可用、速度快、中文与代码块支持好。
- **LaTeX**（`tectonic` / `xelatex`）：需要更成熟的排版能力时使用，优先 `tectonic`。
  - `tectonic`：自包含、按需下载宏包，首次运行需要联网、耗时较长。中文需显式指定 `-V CJKmainfont="SimSun"`。
  - `xelatex`：作为本地回退，走 tinytex，本地编译较快；Pandoc 默认模板依赖 `colortbl.sty` 等宏包，缺失时用 `tlmgr install colortbl` 补齐，否则报 `File 'colortbl.sty' not found`。
- **HTML**（`<chrome|msedge> --headless` / `weasyprint`）：只在需要 CSS 主导的版式或从网页导出时使用，优先 `<chrome|msedge> --headless`。
  - `<chrome|msedge> --headless` 不是 Pandoc 内置 PDF 引擎，需先 `pandoc -s -t html5` 生成 HTML，再用 `<chrome|msedge> --headless --print-to-pdf=...` 转换。
  - `weasyprint` 可直接作为 `--pdf-engine=weasyprint`，但支持面较窄，会忽略不支持的 CSS 并打印警告，属正常现象。

注意不同引擎的 `-V` 变量名不同（如 Typst 用 `mainfont` / `margin`，LaTeX 用 `CJKmainfont` / `geometry`），不要把 Typst 的写法直接套到 LaTeX。

## 基本用法

默认使用本 skill 的模板 `assets/default.typ`：

使用脚本封装 Pandoc 调用（自动处理模板、主题路径、`--root` 与跨盘情况）：

```sh
python <本 skill 目录>/scripts/build-document.py input.md -o output.pdf

# Mocha + 目录
python <本 skill 目录>/scripts/build-document.py input.md -o output-mocha.pdf \
  --theme mocha --toc --toc-depth 2

# 其余 Pandoc 参数直接追加
python <本 skill 目录>/scripts/build-document.py input.md -- -V fontsize=12pt
```

默认输出为与输入同目录、同名的 `.pdf`；`--` 后的参数原样传给 Pandoc。需要绕过脚本直接调用 Pandoc 时，模板需要 `theme` 与 `theme-file`（指向 `.tmTheme`）两个变量，并注意 Typst 只接受相对 `--root` 的路径（不接受 `~` 与盘符）。

不加 `--template` 时使用 Pandoc 内置 Typst 模板：纸张为 US Letter、不指定中文字体、无页眉页脚，仅适合临时预览。

模板默认西文 `Segoe UI`、中文 `Microsoft YaHei`（回退 `Noto Sans SC`、`SimSun`），代码默认 `Sarasa Mono SC`（自带中文等宽字形）；可用 `typst fonts` 查询系统字体。脚本会在编译前校验经 Pandoc 处理后的字体变量是否存在。

## 默认版式

`assets/default.typ` 在用户未另行指定时采用以下默认值。

### 页面

| 项目   | 默认值                                          |
| ------ | ----------------------------------------------- |
| 纸张   | A4                                              |
| 页边距 | 上下 2.4 cm，左右 2.2 cm                        |
| 页眉   | 文档标题，第 2 页起，右对齐                     |
| 页脚   | 第 X 页 / 共 Y 页，居中                         |
| 目录   | 标题“目录”，深度取 `--toc-depth`，条目间距 1 em |

### 文本与标题

| 项目      | 默认值                              |
| --------- | ----------------------------------- |
| 字号/行距 | 11 pt / 1.35 倍                     |
| 标题      | 居中 1.6 em 加粗，作者与日期居中    |
| 块级元素  | 列表、代码块、表格等段前段后 1.1 em |
| 章节标题  | 主题 heading 色；字号与间距见下表   |

字体默认值与回退链见「字体」节。

h1–h6 字号与间距（段前、段后为正文字号倍数，随级别单调递减）：

| 级别 | 字号    | 段前 | 段后 |
| ---- | ------- | ---- | ---- |
| h1   | 1.4 em  | 2.8  | 2.2  |
| h2   | 1.2 em  | 2.05 | 1.65 |
| h3   | 1 em    | 1.8  | 1.5  |
| h4   | 0.95 em | 1.55 | 1.3  |
| h5   | 0.9 em  | 1.5  | 1.28 |
| h6   | 0.85 em | 1.45 | 1.26 |

### 配色与代码

| 项目     | 默认值                                                                         |
| -------- | ------------------------------------------------------------------------------ |
| 配色     | Catppuccin 1.8.0；默认 Latte，`theme: mocha` 切换暗色 Mocha（铺满页背景）      |
| 章节标题 | Latte mauve `#8839ef` / Mocha mauve `#cba6f7`                                  |
| 链接     | Latte blue `#1e66f5` / Mocha blue `#89b4fa`                                    |
| 代码块   | 按主题取底色与边框；长行按页宽自动折行；语法高亮使用 `assets/themes/*.tmTheme` |

覆盖默认值：在 Markdown 顶部写 YAML front matter 或传 `-V`。例如：

```yaml
---
papersize: a4
latinfont: "Times New Roman"
cjkfont: SimSun
fontsize: 12pt
linestretch: 1.5
margin:
  top: 2.5cm
  bottom: 2.5cm
  left: 2cm
  right: 2cm
theme: latte
---
```

补充偏好：

- 只在用户明确要求时更换纸张或边距；论文/报告默认 A4。
- `theme` 只接受 `latte` 或 `mocha`，默认 `latte`；未指定颜色时保持 Latte，不要默认输出大面积深色页面。
- 主题覆盖页面背景、正文、标题、链接、列表符号、代码块、表格与页眉页脚。
- `-V page-numbering=none` 可关闭页码；`-V section-numbering=1.1` 启用章节编号。
- 模板默认 `lang=zh`，中文排版无需设置 `lang`。显式设置 `lang: zh-CN` 时 Pandoc 会打印 `Could not load translations for zh-CN` 和 `The term Abstract has no translation defined` 两条警告，属正常现象。
- Typst 的纸张名与 LaTeX 不同（如 `us-letter`；模板已兼容 `letter`/`legal` 别名）。
- 相对资源路径：先 `cd` 到 Markdown 所在目录最稳妥；否则用 `--resource-path=<包含资源的目录>`（通常是 Markdown 所在目录）。

## 字体

字体与主题配色正交：`theme` 只控制颜色与语法高亮，字体由以下独立变量控制。

| 变量        | 默认值                     | 用途                   |
| ----------- | -------------------------- | ---------------------- |
| `latinfont` | `Segoe UI`                 | 西文与数字             |
| `cjkfont`   | `Microsoft YaHei`          | 中文与中文标点         |
| `mainfont`  | 未设置                     | 同时设置西文与中文首选 |
| `codefont`  | `Sarasa Mono SC`           | 代码（含代码中文）     |
| `mathfont`  | `New Computer Modern Math` | 数学公式               |

- **字体回退顺序**（Typst 按列表顺序查找字形）：
  - 正文：`latinfont` → `cjkfont` → `Microsoft YaHei`、`Noto Sans SC`、`SimSun`；
  - 代码：`codefont` → `Sarasa Mono SC`、`DejaVu Sans Mono`、`Microsoft YaHei`、`Noto Sans SC`、`SimSun`（与正文中文字体独立）；
  - 数学：`mathfont` → `New Computer Modern Math` → 中文回退链；
  - 用户指定的字体在前，默认回退链自动追加并去重，覆盖首选字体不会丢失回退。

- **中西文分离**：Typst 通过字体回退实现中西文分工。`latinfont` 缺中文字形时，中文自动回退到 `cjkfont`；若 `latinfont` 自身包含中文字形（如 `Microsoft YaHei`），中文会使用 `latinfont`，此时需换用不含中文字形的 `latinfont`。

- **代码中文**：`codefont` 默认 `Sarasa Mono SC`（自带中文等宽字形），代码中的中文由代码字体栈负责，不受 `cjkfont` 影响。

- **列表写法**：字体变量可写 YAML 列表，顺序即优先级：

  ```yaml
  latinfont: [Times New Roman, Georgia]
  cjkfont: SimSun
  codefont: Cascadia Mono
  mathfont: Cambria Math
  ```

- **可用性检查**：`scripts/build-document.py` 会先用 Pandoc 解析实际生效的字体变量（覆盖 YAML front matter、`-V` / `-M`、`--metadata-file`、defaults 文件与 Lua filter），再用 `typst fonts` 校验；字体缺失时在编译前报错并返回非 `0`。若 `typst fonts` 自身失败则只警告并跳过校验。

## 常用选项

- 目录：`--toc --toc-depth=2`
- 代码高亮：默认启用 skylighting，按需 `--highlight-style=<style>`
- 元数据：在 Markdown 顶部写 YAML front matter（`title` / `author` / `date`）或 `-V` 传入
- 模板：`<本 skill 目录>/assets/default.typ`（`scripts/build-document.py` 会自动传入）。Pandoc 的 `--template` 替换整篇文档模板，必须传入整份 `.typ` 文件（模板自带 `conf` 函数），不能只传一个模块文件
- 可用模板变量（YAML 或 `-V`）：`papersize`、`mainfont`、`latinfont`、`cjkfont`、`codefont`、`mathfont`、`fontsize`、`linestretch`、`margin`（映射）、`page-numbering`、`section-numbering`、`lang`、`region`、`linkcolor`、`title`、`subtitle`、`author`、`date`、`abstract`、`thanks`、`keywords`、`columns`、`theme`、`theme-file`

## 验收

逐项检查，不要只看生成成功：

- 页数与版面：`pdfinfo output.pdf` 的 `Pages` 与内容长度相符；使用默认模板时 `Page size` 为 A4（`595.276 x 841.89 pts`）。
- 中文可提取：`pdftotext -enc UTF-8 output.pdf - | head` 能读到中文正文；不加 `-enc UTF-8` 时可能丢中文，不要据此误判。
- 字体嵌入：`pdffonts output.pdf` 中所有字体 `emb=yes`；中文字体应是预期字体（如 Microsoft YaHei / SimSun），而不是回退的 KaiTi / LiSu。
- 配色：Latte 页面背景为 `#eff1f5`、Mocha 为 `#1e1e2e`；标题/链接/代码块语法高亮可读，深色主题下不应出现低对比度的深色语法色。
- 无缺字/豆腐块、代码块不溢出：`pdftoppm -png -r 100 output.pdf page` 渲染后目视检查；长代码行应折行且不越出页边。
- 目录：带 `--toc` 时 `pdftotext -enc UTF-8 output.pdf -` 能看到“目录”以及与正文一致的条目。
- 页眉页脚：超过 1 页时能看到页脚“第 X 页 / 共 Y 页”，第 2 页起页眉含文档标题。
- 体积：纯文本中文文档通常 ≤ 2 MB；明显超出时检查是否嵌入了未子集化字体或过大的图片。

## 维护

- 修改默认版式时，同时更新 `assets/default.typ` 与本文件的「默认版式」表，保持两者一致。
- 修改默认字体、回退链或字体变量时，同步更新模板 `conf`、`scripts/build-document.py` 的 `FONT_VARIABLES` 与本文件「字体」表（默认字体只在模板中维护）。
- Catppuccin 色值来自官方 palette 1.8.0；升级配色版本时同步更新 `assets/themes/` 下的调色板 `.typ` 与 `.tmTheme` 文件。
- 升级 Pandoc 后，对照 `pandoc -D typst` 比较内置 Typst 模板的变化（变量、`conf` 参数、目录与参考文献处理），必要时同步到 `assets/default.typ`。
- 主题实现：调色板在 `assets/themes/catppuccin-{latte,mocha}.typ`，通过 Pandoc partial 自动引入；语法高亮是标准 `.tmTheme` 文件 `assets/themes/catppuccin-{latte,mocha}.tmTheme`，由 `-V theme-file=<路径>` 传给 Typst。`theme` 与 `theme-file` 需选同一套（Latte 配 `catppuccin-latte.tmTheme`，Mocha 配 `catppuccin-mocha.tmTheme`），脚本会自动处理；直接调用 Pandoc 时需配合 `--pdf-engine-opt="--root=<root>"` 传相对该 root 的路径。
- `assets/themes/*.tmTheme` 来自 catppuccin/bat `themes/Catppuccin Latte.tmTheme`、`Catppuccin Mocha.tmTheme`，是可直接替换的标准 tmTheme 文件；`scripts/build-document.py` 负责解析并传入路径。
- 修改 `scripts/build-document.py` 后运行 `ruff check`、`ruff format --check`、`ty check` 保持通过。
- 调色板 `.typ` 依靠 Pandoc partial 加载，因此 `assets/themes/` 目录必须与 `default.typ` 保持相对位置不变。
- 用户提出新的版式偏好时更新模板与本节，而不是在每个任务里临时改参数。

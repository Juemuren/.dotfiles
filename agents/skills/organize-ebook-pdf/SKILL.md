---
name: organize-ebook-pdf
description: 整理扫描版或排版混乱的电子书 PDF：删去扉页、版权页等干扰阅读的页面，用统一模板生成封面，补全 PDF 目录，执行全文 OCR 并写入元数据。当需要清理电子书、重建目录、为扫描版 PDF 添加文本层或修正元数据时使用；不要用于普通文档阅读、简单格式转换或与电子书整理无关的 PDF 加工。
---

# 整理电子书 PDF

面向从 zlib 等渠道下载的扫描版电子书，任务包括：

- 去掉影响阅读体验的页面
- 用统一模板生成封面并替换
- 按目录页补全书签
- 补齐全书文本层并写入元数据

成品是一本可直接阅读的 PDF。

## 处理顺序

1. 备份原文件：同目录保留 `<原名>.orig.pdf`，产物另存新文件，不覆盖原件
2. 探测：判断是否已有文本层（决定是否 OCR），定位扉页、版权页、目录页与封底
3. 全文 OCR（需要时）：扫描件没有文本层，删页定位与目录页解析都依赖 OCR 文本，所以 OCR 必须早于删页
4. 生成封面
5. 删页、重排、插入封面、写书签、写元数据（见脚本）
6. 验收（见验收，全部通过才算完成）

## 脚本

整理动作固化为 `scripts/finalize-pdf.py`（依赖 PyMuPDF，由 `uv run --script` 自动准备环境，无需手工安装）：

```sh
uv run --script <skill-dir>/scripts/finalize-pdf.py inspect book.pdf
uv run --script <skill-dir>/scripts/finalize-pdf.py text book.pdf --pages 5-7
uv run --script <skill-dir>/scripts/finalize-pdf.py render book.pdf 5 -o page5.png --dpi 120
uv run --script <skill-dir>/scripts/finalize-pdf.py build book.pdf \
  --pages 3-12,15-z --cover cover.pdf --bookmarks toc.json \
  --title '书名' --author '作者' -o out.pdf
uv run --script <skill-dir>/scripts/finalize-pdf.py verify out.pdf \
  --expect-pages 198 --bookmarks toc.json \
  --title '书名' --author '作者' --spot-pages 2,100,198
```

- `inspect` 输出 JSON：页数、各页尺寸、元数据、文本层覆盖情况、现有书签、未嵌入字体
- `text` 提取指定页文本，页间以换页符分隔；`render` 把单页渲染成图片供目视核对
- 这两条仅在 Poppler 提取或渲染异常时使用，平时直接用 Poppler
- `build` 的 `--pages` 为保留页在原文件中的页码（按最终顺序，支持 `3-12,15-z`），`--cover` 只能是单页且尺寸须与正文一致
- `build` 会先校验书签 JSON 与页码范围再写入，校验失败不产出文件
- 页面操作、书签、元数据都由 `build` 一次重写完成，不要拆成多次重写
- 依赖在脚本头部的 PEP 723 中声明：首次运行会自动联网缓存环境，之后可加 `--offline`

## 删页范围

应删：

- 扉页、版权页、出版说明与致谢、推荐语、广告页、封底
- 扫描空白页（带有页码的不要删）、重复页
- 原封面页（由生成封面取代）

应留：

- 目录页
- 前言、序言、后记等属于正文的内容

判定方式：结合页面渲染目视确认与文本层内容判断，不按页码猜。

## 页码换算

目录页上写的是印刷页码（逻辑页码），不是 PDF 物理页序。书签必须写成处理完成后的物理页码：

- 书签页码 = 该页在原文件的物理页序 − 它之前被删除的页数 + 1（封面占第 1 页）
- 前言、序等前置部分若用罗马数字页码，按其原文件的物理页序定位，不套用印刷页码
- 无法定位的目录项，先用标题文本在该页附近核对；仍不确定就保留其原有物理页序并在交付说明中列出，不要猜

## 封面

封面版式必须统一：样式集中在 `assets/cover.svg`（占位符 `@TITLE@` / `@AUTHOR@` / `@YEAR@`），由 `scripts/make-cover.py` 渲染；用户提出新的审美偏好时改模板或下表默认值。

| 项目     | 默认值                                                   |
| -------- | -------------------------------------------------------- |
| 页面尺寸 | 与正文页完全一致，脚本从原书读取；不把像素画布当页面尺寸 |
| 设计画布 | 高 2400 单位，宽按正文页宽高比推出                       |
| 背景     | 竖向渐变 `#1b2a41` -> `#0b1020`                          |
| 书名     | 96 号白色，水平居中，位于画布顶部约 19% 处               |
| 作者     | 56 号 `#c9d6e8`，书名下方；缺失时留空                    |
| 年份     | 40 号 `#c9d6e8`，底部居中                                |
| 字体     | 中西文同一字族：Windows 微软雅黑，Linux 任一中文字体     |

```sh
python <skill-dir>/scripts/make-cover.py --like book.pdf -o cover.pdf
```

- `--like` 取页面尺寸；未给 `--title` / `--author` 时用原 PDF 元数据兜底
- 没有 `--like` 时用 `--page-size 420x595`（点）指定；两者都缺省按 360x540
- 输出用 `.png` 后缀只渲染图片，便于目视核对版式

## 书签数据

目录写成 JSON，键名小写、页码从 1 开始，按上节换算为处理后的物理页码：

```json
{
  "bookmarks": [
    { "title": "封面", "page": 1 },
    { "title": "第一章", "page": 2, "kids": [{ "title": "第一节", "page": 3 }] }
  ]
}
```

- 层级跟随目录页；目录页层级不清时按缩进推断
- 首项可放「封面」指向第 1 页
- 同名书签可以指向不同页，页码顺序不限，由层级本身表达结构

## 元数据

- 必须写入 Title、Author，中文不得乱码
- 写入元数据不得破坏已有书签、文本层与页面尺寸

## 工具分工

| 用途                                               | 工具                                       |
| -------------------------------------------------- | ------------------------------------------ |
| 写操作（删页、重排、封面、书签、元数据）           | `scripts/finalize-pdf.py build`            |
| 结构化判定（页数、尺寸、文本层、字体、书签、结构） | `scripts/finalize-pdf.py inspect / verify` |
| 探索性文本提取（读目录页、定位待删页面）           | Poppler `pdftotext`                        |
| 探索性渲染（目视核对页面）                         | Poppler `pdftoppm`                         |
| 全文 OCR                                           | OCRmyPDF                                   |
| 封面生成                                           | ImageMagick + `scripts/make-cover.py`      |

边界：

- **写入**：只通过 `finalize-pdf.py build`，其它工具不改动文档
- **判定**：通过/不通过只看 `finalize-pdf.py inspect` / `verify` 的输出，包括页数、尺寸、字体嵌入、文本层、书签和结构；Poppler 的结果只作参考
- **阅读**：读目录页、找待删页面、目视核对页面用 Poppler（`pdftotext -layout`、`pdftoppm`）；无输出、乱码或失败时才改用 `finalize-pdf.py text` / `render`，与脚本结果不一致时不影响判定
- **兜底**：`mutool` 仅在 Poppler 与脚本都处理不了时使用；Ghostscript 不直接调用，只是 OCRmyPDF 内部可能用到的依赖

## 验收

以下全部满足才算完成：

| 判据                    | 判定方式                                                                                                       |
| ----------------------- | -------------------------------------------------------------------------------------------------------------- |
| 文件结构完好            | `verify` 通过，且 `inspect` 的 `repaired` 为 `false`                                                           |
| 页数正确                | `verify --expect-pages` 等于 原页数 − 删除页数 + 1（封面）                                                     |
| 封面为第 1 页且尺寸一致 | `verify` 通过（封面页尺寸与正文主尺寸一致；扫描件个别页尺寸轻微差异只提示）；渲染第 1 页目视核对书名、作者无误 |
| 正文可搜索              | `verify --spot-pages` 抽查正文前段、中段、末段三页均有可提取文本；再用 `pdftotext -f N -l N` 复核文字连贯      |
| 字体全部嵌入            | `verify` 报 `fonts embedded`，无未嵌入字体                                                                     |
| 书签齐全且落点正确      | `verify --bookmarks toc.json` 比对标题、层级、页码；再抽查落点页正文与标题一致                                 |
| 元数据正确              | `verify --title / --author` 比对通过，中文无乱码                                                               |
| 原件保留                | 备份 `<原名>.orig.pdf` 存在且内容未被改写                                                                      |

// Pandoc Typst 模板：A4、中文字体、页眉页脚、页码、目录、代码折行
//
// 用法：
//   pandoc input.md -o output.pdf --pdf-engine=typst \
//     --template=<本文件路径>
//
// 所有版式均可通过 YAML front matter 或 -V 覆盖：
//   papersize / mainfont / latinfont / cjkfont / codefont / mathfont /
//   fontsize / linestretch / page-numbering / section-numbering / margin / lang / theme
// 配色主题 theme 可选 latte（亮色，默认）或 mocha（暗色）；
// 调色板位于同目录 themes/*.typ（通过 Pandoc partial 引入），
// 语法高亮使用 themes/*.tmTheme，通过 -V theme-file=<路径> 传入。
// 例如：
//   ---
//   papersize: a4
//   mainfont: SimSun
//   fontsize: 12pt
//   linestretch: 1.5
//   margin: { top: 2.5cm, bottom: 2.5cm, left: 2cm, right: 2cm }
//   page-numbering: "1"
//   theme: mocha
//   ---

#set terms(hanging-indent: 1.5em)

$if(highlighting-definitions)$
// syntax highlighting functions from skylighting:
$highlighting-definitions$

$endif$

#let content-to-string(content) = {
  if content.has("text") {
    content.text
  } else if content.has("children") {
    content.children.map(content-to-string).join("")
  } else if content.has("body") {
    content-to-string(content.body)
  } else if content == [ ] {
    " "
  }
}

#let merge-fonts(primary, fallback) = {
  let out = ()
  for name in primary + fallback {
    if name != none and name != "" and name not in out {
      out += (name,)
    }
  }
  out
}

// 主题通过 Pandoc 模板 partial 引入（相对本模板所在目录）：
// assets/themes/catppuccin-latte.typ、assets/themes/catppuccin-mocha.typ（调色板）
$themes/catppuccin-latte.typ()$

$themes/catppuccin-mocha.typ()$

#let conf(
  title: none,
  subtitle: none,
  authors: (),
  keywords: (),
  date: none,
  abstract-title: none,
  abstract: none,
  thanks: none,
  cols: 1,
  margin: (x: 2.2cm, y: 2.4cm),
  paper: "a4",
  lang: "zh",
  region: "cn",
  mainfont: none,
  latinfont: none,
  cjkfont: none,
  fontsize: 11pt,
  mathfont: none,
  codefont: none,
  linestretch: 1.35,
  sectionnumbering: none,
  linkcolor: none,
  citecolor: none,
  filecolor: none,
  pagenumbering: "1",
  theme: "latte",
  themefile: none,
  doc,
) = {
  let c = if theme == "mocha" { catppuccin-mocha-palette } else { catppuccin-latte-palette }
  let pagenum = if pagenumbering == "none" or pagenumbering == none { none } else { pagenumbering }
  let link-fill = if linkcolor != none { rgb(content-to-string(linkcolor)) } else { c.link }
  let cite-fill = if citecolor != none { rgb(content-to-string(citecolor)) } else { c.link }
  let paper-resolved = if paper == "letter" { "us-letter" } else if paper == "legal" { "us-legal" } else { paper }

  // 字体回退：西文字体在前、中文字体在后，再追加默认回退链并去重。
  // Typst 按列表顺序查找字形：西文字体应选不含中文字形的字体，
  // 中文字符才会回退到 cjkfont；代码字体栈与正文中文字体独立。
  let cjk-fallback = ("Microsoft YaHei", "Noto Sans SC", "SimSun")
  let main-pref = if mainfont != none { mainfont } else { () }
  let latin-pref = if latinfont != none { latinfont } else if main-pref != () { main-pref } else { ("Segoe UI",) }
  let cjk-pref = if cjkfont != none { cjkfont } else if main-pref != () { main-pref } else { ("Microsoft YaHei",) }
  let font-stack = merge-fonts(merge-fonts(latin-pref, cjk-pref), cjk-fallback)
  let code-stack = merge-fonts(
    if codefont != none { codefont } else { ("Sarasa Mono SC",) },
    ("Sarasa Mono SC", "DejaVu Sans Mono", "Microsoft YaHei", "Noto Sans SC", "SimSun"),
  )
  let math-stack = merge-fonts(
    if mathfont != none { mathfont } else { ("New Computer Modern Math",) },
    ("New Computer Modern Math", "Microsoft YaHei", "Noto Sans SC", "SimSun"),
  )

  set document(
    title: title,
    keywords: keywords,
  )
  set document(
    author: authors.map(author => content-to-string(author.name)).join(", ", last: " & "),
  ) if authors != none and authors != ()

  set page(
    paper: paper-resolved,
    fill: c.bg,
    margin: margin,
    numbering: pagenum,
    columns: cols,
  )
  set page(
    header: context {
      if pagenum != none and counter(page).get().first() > 1 and title != none {
        align(right, text(size: 0.78em, fill: c.muted, content-to-string(title)))
      }
    },
    footer: context {
      if pagenum != none {
        align(center, text(size: 0.85em, fill: c.muted)[
          第 #counter(page).display() 页 / 共 #counter(page).final().first() 页
        ])
      }
    },
  )

  set par(
    justify: true,
    leading: linestretch * 0.65em,
  )
  // 列表、代码块等块级元素与上下文保持较紧间距，
  // 避免其默认段前间距盖过标题的段后间距
  set block(spacing: 1.1em)
  set table(inset: 6pt, stroke: 0.3pt + c.tableBorder)
  set text(
    lang: lang,
    region: region,
    size: fontsize,
    font: font-stack,
    fill: c.fg,
  )
  show math.equation: set text(font: math-stack)
  set raw(theme: if themefile != none { themefile } else { auto })
  show raw: set text(font: code-stack)
  show raw.where(block: false): set text(size: 0.9em, fill: c.inlineCode)
  show quote.where(block: true): set text(fill: c.subtitle)

  set heading(numbering: sectionnumbering)
  show heading: set text(fill: c.heading)
  // 标题间距按正文字号（fontsize）计算，
  // 避免 em 随标题字号变化导致系数不单调
  show heading.where(level: 1): set block(above: 2.8 * fontsize, below: 2.2 * fontsize)
  show heading.where(level: 2): set block(above: 2.05 * fontsize, below: 1.65 * fontsize)
  show heading.where(level: 3): set block(above: 1.8 * fontsize, below: 1.5 * fontsize)
  show heading.where(level: 4): set block(above: 1.55 * fontsize, below: 1.3 * fontsize)
  show heading.where(level: 5): set block(above: 1.5 * fontsize, below: 1.28 * fontsize)
  show heading.where(level: 6): set block(above: 1.45 * fontsize, below: 1.26 * fontsize)
  show heading.where(level: 4): set text(size: 0.95em)
  show heading.where(level: 5): set text(size: 0.9em)
  show heading.where(level: 6): set text(size: 0.85em)
  show outline.entry: set block(spacing: 1em)
  set list(marker: text(fill: c.marker)[•])

  show link: set text(fill: link-fill)
  show ref: set text(fill: cite-fill)
  show link: this => {
    if filecolor != none and type(this.dest) == label {
      text(this, fill: rgb(content-to-string(filecolor)))
    } else {
      text(this)
    }
  }

  // 代码块：保留语法高亮，同时按可用宽度折行，避免溢出页面
  show raw.where(block: true): it => layout(size => {
    let fsize = 0.88 * fontsize
    let inset = 8pt
    let avail = size.width - 2 * inset
    let w(ch) = measure(text(font: code-stack, size: fsize, ch)).width
    set text(font: code-stack, size: fsize)
    block(
      width: 100%,
      fill: c.codeBg,
      inset: inset,
      radius: 2pt,
      stroke: 0.3pt + c.codeBorder,
      {
        for line in it.lines {
          let s = line.text
          if s.len() == 0 {
            text(" ")
            linebreak()
            continue
          }
          let cur = ""
          let curw = 0pt
          for ch in s.clusters() {
            let cw = w(ch)
            if curw + cw > avail and cur != "" {
              raw(cur, lang: it.lang, block: false)
              linebreak()
              cur = ""
              curw = 0pt
            }
            cur += ch
            curw += cw
          }
          raw(cur, lang: it.lang, block: false)
          linebreak()
        }
      }
    )
  })

  if title != none {
    place(top, float: true, scope: "parent", clearance: 4mm, block(below: 1em, width: 100%)[
      #align(center, block[
        #text(weight: "bold", size: 1.6em, hyphenate: false, fill: c.heading)[#title #if thanks != none {
            footnote(thanks, numbering: "*")
            counter(footnote).update(n => n - 1)
          }]
        #(
          if subtitle != none {
            parbreak()
            text(weight: "bold", size: 1.25em, hyphenate: false, fill: c.heading)[#subtitle]
          }
        )])
      #if authors != none and authors != [] {
        let count = authors.len()
        let ncols = calc.min(count, 3)
        align(center, grid(
          columns: (auto,) * ncols,
          column-gutter: 2em,
          row-gutter: 1.5em,
          ..authors.map(author => align(center)[
            #author.name \
            #author.affiliation \
            #author.email
          ])
        ))
      }
      #if date != none {
        align(center)[#block(inset: 1em)[
            #text(fill: c.subtitle)[#date]
          ]]
      }
      #if abstract != none {
        block(inset: 2em)[
          #text(weight: "semibold")[#abstract-title] #h(1em) #abstract
        ]
      }
    ])
  }
  doc
}

$if(smart)$
$else$
#set smartquote(enabled: false)
$endif$

$for(header-includes)$
$header-includes$

$endfor$

#show: doc => conf(
$if(title)$
  title: [$title$],
$endif$
$if(subtitle)$
  subtitle: [$subtitle$],
$endif$
$if(author)$
  authors: (
$for(author)$
$if(author.name)$
    ( name: [$author.name$],
      affiliation: [$author.affiliation$],
      email: [$author.email$] ),
$else$
    ( name: [$author$],
      affiliation: "",
      email: "" ),
$endif$
$endfor$
    ),
$endif$
$if(keywords)$
  keywords: ($for(keywords)$"$keywords/nowrap$"$sep$,$endfor$),
$endif$
$if(date)$
  date: [$date$],
$endif$
$if(lang)$
  lang: "$lang$",
$endif$
$if(theme)$
  theme: "$theme$",
$endif$
$if(theme-file)$
  themefile: "$theme-file$",
$endif$
$if(region)$
  region: "$region$",
$endif$
$if(abstract-title)$
  abstract-title: [$abstract-title$],
$endif$
$if(abstract)$
  abstract: [$abstract$],
$endif$
$if(thanks)$
  thanks: [$thanks$],
$endif$
$if(margin)$
  margin: ($for(margin/pairs)$$margin.key$: $margin.value$,$endfor$),
$endif$
$if(papersize)$
  paper: "$papersize$",
$endif$
$if(mainfont)$
  mainfont: ($for(mainfont)$"$mainfont$",$endfor$),
$endif$
$if(latinfont)$
  latinfont: ($for(latinfont)$"$latinfont$",$endfor$),
$endif$
$if(cjkfont)$
  cjkfont: ($for(cjkfont)$"$cjkfont$",$endfor$),
$endif$
$if(fontsize)$
  fontsize: $fontsize$,
$endif$
$if(mathfont)$
  mathfont: ($for(mathfont)$"$mathfont$",$endfor$),
$endif$
$if(codefont)$
  codefont: ($for(codefont)$"$codefont$",$endfor$),
$endif$
$if(linestretch)$
  linestretch: $linestretch$,
$endif$
$if(section-numbering)$
  sectionnumbering: "$section-numbering$",
$endif$
$if(page-numbering)$
  pagenumbering: "$page-numbering$",
$endif$
$if(linkcolor)$
  linkcolor: [$linkcolor$],
$endif$
$if(citecolor)$
  citecolor: [$citecolor$],
$endif$
$if(filecolor)$
  filecolor: [$filecolor$],
$endif$
  cols: $if(columns)$$columns$$else$1$endif$,
  doc,
)

$for(include-before)$
$include-before$

$endfor$
$if(toc)$
#outline(
  title: [目录],
  depth: $toc-depth$,
);
$endif$
$body$
$if(citations)$
$for(nocite-ids)$
#cite(label("${it}"), form: none)
$endfor$
$if(csl)$

#set bibliography(style: "$csl$")
$elseif(bibliographystyle)$

#set bibliography(style: "$bibliographystyle$")
$endif$
$if(bibliography)$

#bibliography(($for(bibliography)$"$bibliography$"$sep$,$endfor$)$if(full-bibliography)$, full: true$endif$)
$endif$
$endif$
$for(include-after)$

$include-after$
$endfor$

# TODO

## Agent Skills

- [ ] 名字没想好（防止回归）：对于所有的错误，修复后都优先尝试通过类型系统得到形式化验证，其次进行静态检查，最后才是添加测试。
- [ ] 名字没想好（重构感知）：当实现一个功能会破坏另外一个功能的时候，进行重构
- [x] `convert-video-with-ffmpeg`：将 MP4 视频转为 WebP，以便在 GitHub 等网站的 README 中展示；需要补充个人审美要求。
- [x] `build-documents-with-pandoc`：使用 Pandoc 将 Markdown 转为 PDF，并提供模板。
- [ ] `organize-ebook-pdf`：需要明确验收要求，有待筛选更精简的工具集。

### 设计备注：organize-ebook-pdf

实际用途是整理从 zlib 下载的电子书：去掉扉页、版权页、出版商的话、封底等影响阅读体验的页面，根据目录页补全 PDF 目录，补齐可能缺失的封面，并实现全书 OCR。封面改用 ImageMagick 按可控模板生成。

候选工具较多，还需筛选：

| 用途                                               | 候选工具        |
| -------------------------------------------------- | --------------- |
| 页面选择、拆分、合并、重排、结构性修改             | qpdf            |
| 文本提取、搜索、元数据检查、页面渲染               | Poppler utils   |
| PDF 检查、文本提取、搜索、页面渲染及通用处理       | MuPDF（mutool） |
| OCR                                                | OCRmyPDF        |
| 上述工具不方便完成的高级操作（Bug 有点多，待考虑） | pdfcpu          |
| 其它工具无法处理的异常 PDF，作为最后选择           | Ghostscript     |

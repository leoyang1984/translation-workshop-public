# 翻译工作间 · translation-workshop

把你**合法持有**的电子书（**PDF 或 EPUB**）程序化提取成干净的 markdown，再由 AI
逐章翻译成中文的一套口令驱动工作流。提取是 **0 token**（纯 Python），翻译可逐章中断/续作。

[English README](README.en.md)

> ⚠️ **版权声明**：本仓库只包含**工具与流程**，不含任何受版权保护的书籍内容。
> 请仅对你**合法拥有**的电子书使用本工具，提取与翻译的产物**仅供个人学习**，
> 切勿公开传播受版权保护书籍的全文或译本。仓库已用 `.gitignore` 排除 `sources/`
> 和 `books/` 下的一切书内容，确保你不会误把书的正文/译文提交上来。

## 它解决什么

手动把一本技术书译成中文，难点不在"翻译"本身，而在：
- 从 PDF/EPUB 里**干净地**抠出正文（保留章节、表格、代码块、图片、边栏），且不烧 token；
- 翻译是个**长活儿**，需要能随时中断、下次精确续上；
- 术语、排版要**全书一致**。

本工作间用两个 0 token 的 Python 脚本 + 一套约定来解决这些，AI 只在"翻译"这一步介入。

## 组成

| 文件 | 作用 |
|---|---|
| `extract.py` | 提取器。`inspect` 侦察结构；`extract` 把 PDF/EPUB 转成 `en/*.md`（每章一文件）+ 图片，并写 `book.json` 记录参数。**0 token** |
| `status.py` | 进度对账。扫描 `sources/`（未开始的书）、`books/`（翻译中/已完成），并报"下一章"从哪续 |
| `conventions.md` | 术语 + 排版细则（翻译前必读），含可增删的全局术语表 |
| `CLAUDE.md` | 给 AI 编码助手看的操作手册：听到口令「翻译」后照此执行 |

## 目录约定

```
sources/               你的原版书（PDF/EPUB）—— gitignore，不入库
books/<slug>/          每本书一个目录（gitignore，不入库）
  book.json            源文件路径 + 格式 + 提取参数（续译靠它识别）
  en/    NN-*.md        程序化提取的英文（0 token）
  zh/    NN-*.md        中文译文，与 en 同名一一对应（存在=该章已完成）
  images/ *.png|*.jpg   插图 + 封面
  GLOSSARY.md          该书术语表；README.md 目录索引
```

## 环境

```bash
pip install PyMuPDF ebooklib beautifulsoup4 lxml
```
- PDF 用 PyMuPDF（`fitz`）；EPUB 用 `ebooklib` + `beautifulsoup4`。

## 用法

### 1. 把书放进 `sources/`，跑进度对账
```bash
python3 status.py
```

### 2. 侦察结构（0 token）
```bash
python3 extract.py inspect "sources/你的书.epub"
```
- **PDF**：看是否数字文本（非扫描）、有无 TOC、各级条目数、正文/标题字号。
- **EPUB**：看 spine 文档数、TOC、图片数（基于 HTML，结构更干净）。
- 无 TOC / 扫描件 → 不适用，需 OCR 或手工定边界。

### 3. 校准并提取（0 token）
```bash
# EPUB（结构干净，通常无需调参）
python3 extract.py extract "sources/你的书.epub" --out books/your-slug

# PDF（需从 inspect 报告里人工挑字号与章标题正则）
python3 extract.py extract "sources/你的书.pdf" --out books/your-slug \
    --heading-sizes 20,16,12 --unit-regex "^Chapter \d+" \
    --extra-units "Introduction,Appendix" --skip "Index,EULA"
```
- 结尾自动 VERIFY；MISSING 应为 0 或个位数，缺很多=字号挑错，重挑重跑。
- EPUB 提取器会把 `<img>` 内联为图片引用、`<blockquote>` 代码块还原成 ` ``` ` 围栏、
  边栏/提示框转成 `>` 引用块（保留缩进与换行）。

### 4. 逐章翻译 → `zh/`
读 `conventions.md` 定下术语/排版，一章一文件、与 `en/` 同名，**每译完一章立即写 `zh/` 文件**
——这就是断点：随时停，下次 `status.py` 自动知道续哪章。

### 5. 收尾
生成 `books/<slug>/README.md` 目录索引；核对 zh 文件数 = en、所有 `../images/*` 引用可解析。

## 与 AI 编码助手配合

`CLAUDE.md` 是给 Claude Code 等助手的口令驱动手册：把书丢进 `sources/`，对助手说**「翻译」**，
它就跑 `status.py`、让你选书、走提取 → 逐章翻译 → 收尾。无需每次重述流程。

## 许可证

工具代码以 [MIT](LICENSE) 发布。**你用本工具处理的书籍内容，版权归原作者/出版方所有，与本仓库无关。**

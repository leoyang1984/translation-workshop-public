# 翻译工作间 — 操作手册（口令驱动）

把**合法持有**的电子书（**PDF 或 EPUB**）翻译成中文的固定工作间。用户把原版书丢进 `sources/`，
新开会话只说**口令「翻译」**，你就按本手册执行。**不要重新摸索流程或重问偏好。**

> ⚠️ 仅对用户合法拥有的电子书使用；提取/翻译产物仅供个人学习，勿公开传播受版权内容。
> `.gitignore` 已排除 `sources/` 与 `books/`，确保书内容不会被提交。

## 听到口令「翻译」时，先做这一步

```
python3 status.py
```
它扫描并报告：① `sources/` 里**尚未开始**的书；② `books/` 里**翻译中**的书（已译 X / 共 Y 章，
以及**下一章**从哪开始）；③ **已完成**的书。

然后让用户选：
- 选**翻译中的书** → **续译**：读该书 `book.json`，从 status 报的"下一章"接着译（见"断点续译"）。
- 选**新书**（sources 里的） → 走完整"新书流程"。
- 若 sources 为空且无进行中的书 → 提示用户把 PDF/EPUB 放进 `sources/`。

> 断点判定是**文件系统自动对账**：`en/` 有、`zh/` 没有的第一章 = 下一章。
> 只在整章译完时才写 `zh/` 文件，所以"存在=已完成"，不会重复或丢进度。

## 目录约定

```
sources/               原版书（PDF/EPUB）—— 大文件，不进 git
books/<slug>/          每本书一个目录（slug=书名小写连字符）
  book.json            源文件路径（建议用相对路径）+ 格式 + 提取校准参数
  en/    NN-*.md        程序化提取的英文（0 token）
  zh/    NN-*.md        中文译文，与 en 同名一一对应（存在=该章已完成）
  images/ *.png|*.jpg   插图 + 封面
  README.md            目录索引；GLOSSARY.md 该书术语表
extract.py  status.py  脚本；conventions.md 术语+排版细则（翻译前必读）
```

## 新书流程

**第 1 步 · 侦察（0 token）**：`python3 extract.py inspect sources/<file>`
- **PDF**：看 ① 是否数字文本（非扫描）；② 有无 TOC outline；③ 各 outline 层条目数（定"章=单元"那一层）；④ 探测出的正文/标题字号。
- **EPUB**：看 spine 文档数、TOC、图片数（基于 HTML 提取，结构更干净）。
- 无 TOC、或扫描件 → **停下告诉用户**（这套不适用，需 OCR 或手工定边界）。

**第 2 步 · 校准并提取（0 token）**：
- **PDF**：
  ```
  python3 extract.py extract sources/<file>.pdf --out books/<slug> \
      --heading-sizes <从inspect挑> --unit-regex "<章标题正则,如 ^Chapter \d+>" \
      [--extra-units "Introduction,Appendix"] [--skip "Index,EULA,..."]
  ```
  - `--heading-sizes`：从 inspect 报告里**人工挑**（它常把项目符号字号误当标题、漏掉最小 H4）。
  - `--unit-regex`：只让匹配的 TOC 条目成独立文件（引言/附录走 `--extra-units`）。
  - 结尾自动 **VERIFY**：MISSING 应为 0 或个位数；缺很多=字号挑错，重挑重跑。
- **EPUB**：`python3 extract.py extract sources/<file>.epub --out books/<slug>`
  （HTML 结构自动转 markdown：h1-6→标题、p→段、ul/ol→列表、table→表格、img→图、
  blockquote 含 `<tt>`→代码块 ``` 围栏、否则→ `>` 提示框）。首次跑后**核对章节切分**是否合理。
- 两种格式都会写 `book.json`（记录源路径+参数，供续译；源路径建议存相对路径）。

**第 3 步 · 通读 en/ 修补提取瑕疵**（PDF 尤其需要）：
- 被打平的**表格** → 还原成 markdown 表格。
- 被分页打散、串进正文的**边栏** → 拼回完整，用 `> 引用块`。
- Part 末尾混入的**分隔页文字**（"IN THIS PART…"）→ 丢弃。
- 章首"In This Chapter"已被脚本丢弃；**截断的开篇句** → 自然补全。
- **空图注** → 用描述行补全。

**第 4 步 · 逐章翻译 → zh/**：一章一文件、与 en 同名，**严格按 `conventions.md`**。
**每译完一章立即 Write 该 zh 文件**（这就是断点：随时停，下次 status 自动知道续哪章）。

**第 5 步 · 收尾**：生成 `books/<slug>/README.md` 目录索引；核对 zh 文件数=en、
所有 `../images/*` 引用可解析（grep 一遍）。

## 断点续译

新窗口口令「翻译」→ `python3 status.py` 报"[IN PROGRESS] … next: en/NN-*.md" →
读该书 `book.json` 确认是哪本、`conventions.md` 与该书 `GLOSSARY.md` 回顾术语 →
从 next 那章继续，逐章 Write。译完最后一章再做第 5 步收尾。

## 固定偏好（不用再问）

- 粒度：按章，一章一文件。产出中文为主放 `zh/`，英文留 `en/` 对照。
- 术语：核心技术词**保留英文**，每章首次出现加中文注。细则+全局表见 `conventions.md`。
- 跳过索引/EULA/版权页/目录页。
- 语气：通顺、地道、口语化科普风，不逐字直译。
- URL/代码/产品名原样；`Chapter N`→`第 N 章`。
- 唯一可能要问的：某新领域核心术语该保留还是译出、且 conventions 全局表没有 → 问一次，写进该书 GLOSSARY.md。

## Git / 同步

- `.gitignore` 已排除 `sources/`（大文件源书）和 `books/`（受版权的提取/译文内容）；**只同步**脚本/约定/手册。
- ⚠️ 不要把受版权书籍的正文或译文提交到公开仓库。

## 环境

- PDF 用 PyMuPDF（`fitz`）；EPUB 用 `ebooklib`+`bs4`。`pip install PyMuPDF ebooklib beautifulsoup4 lxml`。
- 提取 0 token；**翻译**是唯一耗用量部分，逐章、可中断续作。

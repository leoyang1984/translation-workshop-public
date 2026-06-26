# translation-workshop

A command-driven workflow for turning ebooks you **legally own** (**PDF or EPUB**) into
clean markdown, then translating them chapter-by-chapter with an AI assistant. Extraction is
**0-token** (pure Python); translation is resumable and can be interrupted at any chapter.

[中文版 README](README.md)

> ⚠️ **Copyright notice**: This repository contains **tools and workflow only** — no
> copyrighted book content. Use it **only on ebooks you legally own**. Extraction and
> translation outputs are **for personal study only**; do not publicly redistribute the full
> text or translations of copyrighted books. `.gitignore` already excludes everything under
> `sources/` and `books/` so you won't accidentally commit book content.

## What it solves

Translating a technical book by hand isn't hard because of the *translating* — it's hard because:
- getting clean body text out of a PDF/EPUB (preserving chapters, tables, code blocks, images,
  sidebars) without burning tokens;
- translation is a **long job** that needs to be interruptible and resume exactly where it left off;
- terminology and formatting must stay **consistent across the whole book**.

This workshop solves all three with two 0-token Python scripts plus a set of conventions. The AI
only steps in for the *translation* part.

## Components

| File | Role |
|---|---|
| `extract.py` | Extractor. `inspect` scouts structure; `extract` turns a PDF/EPUB into `en/*.md` (one file per chapter) + images, and writes `book.json` with the parameters. **0-token** |
| `status.py` | Progress reconciliation. Scans `sources/` (not-yet-started books) and `books/` (in-progress / done), and reports which chapter to resume from |
| `conventions.md` | Terminology + formatting rules (read before translating), with an editable global glossary |
| `CLAUDE.md` | Operating manual for an AI coding assistant: on the command "翻译" (translate), follow this |

## Layout

```
sources/               your source books (PDF/EPUB) — gitignored, never committed
books/<slug>/          one directory per book (gitignored, never committed)
  book.json            source path (use a relative path) + format + extraction params
  en/    NN-*.md        programmatically extracted English (0 token)
  zh/    NN-*.md        translation, 1:1 with en by filename (exists = chapter done)
  images/ *.png|*.jpg   figures + cover
  GLOSSARY.md           per-book glossary; README.md the table of contents
```

## Setup

```bash
pip install PyMuPDF ebooklib beautifulsoup4 lxml
```
- PDF via PyMuPDF (`fitz`); EPUB via `ebooklib` + `beautifulsoup4`.

## Usage

```bash
# 1. Drop a book into sources/, then reconcile progress
python3 status.py

# 2. Scout structure (0 token)
python3 extract.py inspect "sources/yourbook.epub"

# 3. Extract (0 token)
#    EPUB (clean structure, usually no tuning):
python3 extract.py extract "sources/yourbook.epub" --out books/your-slug
#    PDF (pick heading sizes & chapter regex from the inspect report):
python3 extract.py extract "sources/yourbook.pdf" --out books/your-slug \
    --heading-sizes 20,16,12 --unit-regex "^Chapter \d+" \
    --extra-units "Introduction,Appendix" --skip "Index,EULA"

# 4. Translate en/ -> zh/, one chapter per file, writing each immediately (that's the checkpoint)
# 5. Wrap up: generate the book's README index; verify zh count == en and image refs resolve
```

The EPUB extractor inlines `<img>` as image refs, restores `<blockquote>` code listings into
fenced ``` blocks (preserving indentation and line breaks), and turns sidebars/callouts into `>`
quote blocks.

## Working with an AI coding assistant

`CLAUDE.md` is a command-driven manual for assistants like Claude Code: drop a book into
`sources/`, say **"翻译"**, and it runs `status.py`, asks which book, and walks extraction →
chapter-by-chapter translation → wrap-up — no need to restate the workflow each time.

## License

Tool code is released under [MIT](LICENSE). **Any book content you process with these tools
remains the copyright of its original authors/publishers and is unrelated to this repository.**

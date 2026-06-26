#!/usr/bin/env python3
"""
PDF -> per-chapter clean markdown + caption-anchored figures. Zero LLM tokens.

This is a *calibratable template*. Most digital ebooks (For Dummies, O'Reilly,
etc.) extract cleanly with auto-detection. Run `inspect` first, then `extract`.

  python3 extract.py inspect <pdf>
  python3 extract.py extract <pdf> --out books/<slug> \
      [--unit-level N] [--extra-units "Introduction,Appendix"] \
      [--skip "Index,EULA,Title Page,Copyright,Table of Contents"] \
      [--heading-sizes 20,16,12] [--caption "FIGURE|Figure|图"]

Pipeline (see CLAUDE.md for the full method):
  1. inspect  -> page count, outline tree+counts, body/heading font sizes, images
  2. extract  -> writes <out>/en/*.md, <out>/images/*, <out>/zh/ (empty)
  3. verify   -> the missing-headings check below is printed automatically
Then translate en/ -> zh/ chapter by chapter following conventions.md.
"""
import fitz, re, os, sys, argparse, unicodedata, json
from collections import Counter, defaultdict


def norm(s):
    s = unicodedata.normalize("NFKC", s).replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip()


SRC_EXT = (".pdf", ".epub")


def find_source(arg):
    if arg and os.path.isfile(arg):
        return arg
    srcs = ([f for f in os.listdir("sources") if f.lower().endswith(SRC_EXT)]
            if os.path.isdir("sources") else [])
    if len(srcs) == 1:
        return os.path.join("sources", srcs[0])
    sys.exit(f"Specify a source file. sources/ has: {srcs}")


# ---------- font analysis ----------
def body_and_heading_sizes(doc, lo, hi):
    """Return (modal body size, [heading sizes desc]) by sampling bold spans."""
    body = Counter()
    bold = Counter()
    for i in range(lo, hi):
        for b in doc[i].get_text("dict")["blocks"]:
            if b.get("type") != 0:
                continue
            for l in b["lines"]:
                for s in l["spans"]:
                    t = s["text"].strip()
                    if not t:
                        continue
                    sz = round(s["size"])
                    body[sz] += len(t)
                    if "Bold" in s["font"]:
                        bold[sz] += len(t)
    body_size = body.most_common(1)[0][0] if body else 10
    # heading sizes = bold sizes clearly larger than body, not display-art (<=2x)
    cand = sorted([z for z, c in bold.items()
                   if z >= body_size + 2 and z <= body_size * 2.6 and c > 30],
                  reverse=True)
    return body_size, cand[:3]


# ---------- inspect ----------
def inspect(path):
    if path.lower().endswith(".epub"):
        return inspect_epub(path)
    return inspect_pdf(path)


def inspect_pdf(pdf):
    doc = fitz.open(pdf)
    n = doc.page_count
    lo, hi = int(n * 0.1), int(n * 0.9)  # sample the middle (skip front/back matter)
    toc = doc.get_toc()
    empty = sum(1 for i in range(n) if len(doc[i].get_text().strip()) < 20)
    imgs = sum(len(doc[i].get_images(full=True)) for i in range(n))
    caps = 0
    for i in range(n):
        if re.search(r"\bFIGURE\s*\d", doc[i].get_text()):
            caps += 1
    body, heads = body_and_heading_sizes(doc, lo, hi)
    print(f"PDF: {pdf}")
    print(f"pages: {n}   near-empty(text<20): {empty}   "
          f"{'SCANNED?! check before continuing' if empty > n*0.5 else 'text OK (digital)'}")
    print(f"raster images: {imgs}   pages with 'FIGURE' caption: {caps}")
    print(f"body font size: ~{body}   detected heading sizes: {heads}  (-> H2,H3,H4)")
    if not toc:
        print("\n!! NO outline/TOC in PDF. Boundaries must be set manually "
              "(by page ranges or detected headings). Tell the operator.")
        return
    per_level = Counter(l for l, _, _ in toc)
    print(f"\noutline: {len(toc)} entries, levels {dict(sorted(per_level.items()))}")
    print("--- outline tree (level: title -> page) ---")
    for l, t, p in toc:
        if l <= 3:
            print(f"{'  '*(l-1)}L{l}: {norm(t)[:60]}  -> p{p}")
    print("\nPick the unit level (each entry = one output file). For most books "
          "that's the level with chapter-like entries. Use --unit-level / "
          "--extra-units / --skip to refine.")


# ---------- extract ----------
CAP_RE_DEFAULT = r"FIGURE"

def build(doc, toc, unit_level, unit_regex, extra, skip, heading_sizes, cap_word, out):
    os.makedirs(f"{out}/en", exist_ok=True)
    os.makedirs(f"{out}/zh", exist_ok=True)
    os.makedirs(f"{out}/images", exist_ok=True)
    SIZE_MD = {heading_sizes[i]: i + 2 for i in range(len(heading_sizes))}
    toc_level = {norm(t): (l - unit_level + 2) for l, t, p in toc if l >= unit_level}
    # heading level via TOC depth relative to unit level; floor at 2, cap at 5
    toc_level = {k: max(2, min(5, v)) for k, v in toc_level.items()}

    # ---- file units & boundaries ----
    skip_set = {s.strip().lower() for s in skip}
    extra_set = {e.strip().lower() for e in extra}
    ure = re.compile(unit_regex) if unit_regex else None
    units = []
    for l, t, p in toc:
        tn = norm(t)
        # a level-`unit_level` entry is a file unit if it matches unit_regex
        # (when given); standalone front/back sections come via --extra-units.
        at_level = (l == unit_level) and (ure.search(tn) if ure else True)
        keep = at_level or (tn.lower() in extra_set)
        if keep and tn.lower() not in skip_set:
            units.append((tn, p))
    # end boundary = next-unit start, or first skipped section after it, or doc end
    stop_pages = sorted(p for l, t, p in toc if norm(t).lower() in skip_set)
    bounds = []
    starts = sorted(set(p for _, p in units))
    for i, (t, p) in enumerate(units):
        nexts = [q for q in starts if q > p] + [q for q in stop_pages if q > p]
        end = min(nexts) if nexts else doc.page_count + 1
        bounds.append((t, p, end))

    FIGS = render_figures(doc, out, cap_word)

    # heading detection
    CAP_RE = re.compile(rf"^(?:{cap_word})\s*(\d+\s*-\s*\d+)\s*:")
    footer_re = re.compile(r"^(\d{1,3}\s+)?(PART|Part|CHAPTER|Chapter)\s+\d+\b")

    def is_head_span(s):
        return "Bold" in s["font"] and round(s["size"]) in SIZE_MD

    def classify(block):
        lines = block["lines"]
        raw = norm(" ".join("".join(s["text"] for s in l["spans"]) for l in lines))
        raw = re.sub(r"(?<=\w)-\s+(?=\w)", "-", raw)
        if not raw or re.fullmatch(r"\d{1,3}", raw) or (footer_re.match(raw) and len(raw) < 70):
            return None
        spans = [s for l in lines for s in l["spans"] if s["text"].strip()]
        if not spans:
            return None
        big = max(spans, key=lambda s: s["size"])
        bold_frac = sum(len(s["text"]) for s in spans if "Bold" in s["font"]) / max(
            1, sum(len(s["text"]) for s in spans))
        if not raw.startswith(("»", "•")) and is_head_span(big) and bold_frac > 0.6 and len(raw) < 120:
            lvl = toc_level.get(raw) or SIZE_MD.get(round(big["size"]), 4)
            return ("heading", lvl, raw)
        if raw.startswith("»"):
            return ("bullet", raw.lstrip("» ").strip())
        return ("body", raw)

    def dehyph(t):
        return re.sub(r"\s+", " ", re.sub(r"-\s+(?=[a-z])", "", t)).strip()

    def emit(title, p0, p1):
        toks = [t for pno in range(p0, p1) if pno - 1 < doc.page_count
                for t in [classify(b) for b in doc[pno - 1].get_text("dict")["blocks"]
                          if b.get("type") == 0] if t]
        # opener cleanup: drop "In This Chapter" box, dedupe running title, drop-cap
        short = re.sub(r"^(Chapter|CHAPTER)\s+\d+\s+", "", title).strip()
        if toks and toks[0][0] == "body":
            first = toks[0][1]
            if first.startswith(short):
                first = first[len(short):].strip()
            m = re.search(r"\bIN THIS CHAPTER\b", first)
            if m:
                first = first[:m.start()].strip()
                j = 1
                while j < len(toks) and toks[j][0] != "heading":
                    j += 1
                toks = [("body", first)] + toks[j:]
            else:
                toks[0] = ("body", first)
            toks[0] = ("body", re.sub(r"^([A-Z]) ([a-z]{2,})", r"\1\2", toks[0][1]))

        md = [f"# {title}\n"]
        for tok in toks:
            if tok[0] == "heading":
                md.append("\n" + "#" * tok[1] + " " + tok[2] + "\n")
            elif tok[0] == "bullet":
                # expand inline » (L1) and • (L2)
                for k, seg in enumerate(re.split(r"\s*»\s*", "» " + tok[1])):
                    seg = seg.strip()
                    if not seg:
                        continue
                    subs = re.split(r"\s*•\s*", seg)
                    md.append("- " + dehyph(subs[0]))
                    for sub in subs[1:]:
                        md.append("  - " + dehyph(sub))
            else:
                body = dehyph(tok[1])
                cm = CAP_RE.match(body)
                num = cm.group(1).replace(" ", "") if cm else None
                if num and num in FIGS:
                    md.append(f"\n![{body}](../images/fig-{num}.png)\n")
                    md.append(f"*{body}*\n")
                else:
                    md.append(body + "\n")
        return re.sub(r"\n{3,}", "\n\n", "\n".join(md))

    written = []
    for idx, (title, p0, p1) in enumerate(bounds):
        m = re.match(r"(?:Chapter|CHAPTER)\s+(\d+)", title)
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40]
        fn = f"{int(m.group(1)):02d}-chapter" if m else f"{idx:02d}-{slug}"
        with open(f"{out}/en/{fn}.md", "w") as f:
            f.write(emit(title, p0, p1))
        written.append((fn, title))
    return written, FIGS


def render_figures(doc, out, cap_word):
    CAP = re.compile(rf"^(?:{cap_word})\s*(\d+\s*-\s*\d+)\s*:")
    MAIN_X0, MAIN_X1 = 130, 480
    caps = {}
    # cover from page 1
    for img in doc[0].get_images(full=True):
        d = doc.extract_image(img[0])
        open(f"{out}/images/cover.{d['ext']}", "wb").write(d["image"])
        break
    for i in range(1, doc.page_count):
        d = doc[i].get_text("dict")
        tb = [b for b in d["blocks"] if b.get("type") == 0]
        ib = [b for b in d["blocks"] if b.get("type") == 1]
        for b in tb:
            t = norm(" ".join("".join(s["text"] for s in l["spans"]) for l in b["lines"]))
            m = CAP.match(t)
            if not m:
                continue
            num = m.group(1).replace(" ", "")
            cy = (b["bbox"][1] + b["bbox"][3]) / 2
            main = [bb for bb in tb + ib if bb["bbox"][0] > MAIN_X0 - 2 and bb is not b]
            ov = [bb for bb in ib if bb["bbox"][3] > b["bbox"][1] - 60 and bb["bbox"][1] < b["bbox"][3] + 60]
            if ov:
                x0 = min(bb["bbox"][0] for bb in ov); y0 = min(bb["bbox"][1] for bb in ov)
                x1 = max(bb["bbox"][2] for bb in ov); y1 = max(bb["bbox"][3] for bb in ov)
            else:
                above = [bb["bbox"][3] for bb in main if bb["bbox"][3] < cy]
                below = [bb["bbox"][1] for bb in main if bb["bbox"][1] > cy]
                y0 = max(above) + 4 if above else b["bbox"][1]
                y1 = min(below) - 4 if below else b["bbox"][3]
                x0, x1 = MAIN_X0, MAIN_X1
            pix = doc[i].get_pixmap(matrix=fitz.Matrix(200 / 72, 200 / 72),
                                    clip=fitz.Rect(x0 - 4, y0, x1 + 4, y1))
            pix.save(f"{out}/images/fig-{num}.png")
            caps[num] = t
    return caps


def verify(doc, toc, unit_level, written, out):
    want = {norm(t) for l, t, p in toc if l > unit_level}
    have = set()
    for fn, _ in written:
        for line in open(f"{out}/en/{fn}.md"):
            if line.startswith("#"):
                have.add(norm(line.lstrip("# ")))
    missing = sorted(want - have)
    print(f"\nVERIFY  TOC sub-headings: {len(want)}  rendered: {len(want & have)}  "
          f"MISSING: {len(missing)}")
    for mtxt in missing[:20]:
        print("   -", mtxt)
    if missing:
        print("  (a few misses are usually line-wrap mismatches; many misses -> "
              "heading sizes wrong, re-run with --heading-sizes from `inspect`)")


# ====================== EPUB path (ebooklib + bs4) ======================
def _epub_load(path):
    import ebooklib
    from ebooklib import epub
    from bs4 import BeautifulSoup
    book = epub.read_epub(path)
    return book, ebooklib, BeautifulSoup


def inspect_epub(path):
    book, ebooklib, BS = _epub_load(path)
    docs = [it for it in book.get_items_of_type(ebooklib.ITEM_DOCUMENT)]
    imgs = list(book.get_items_of_type(ebooklib.ITEM_IMAGE))
    toc = book.toc
    print(f"EPUB: {path}")
    print(f"spine documents (xhtml): {len(docs)}   images: {len(imgs)}")
    def flat(t, d=0):
        for e in t:
            if isinstance(e, tuple):
                link, kids = e[0], e[1]
                print(f"{'  '*d}- {getattr(link,'title','?')}  -> {getattr(link,'href','')}")
                flat(kids, d + 1)
            else:
                print(f"{'  '*d}- {getattr(e,'title','?')}  -> {getattr(e,'href','')}")
    print("--- TOC ---")
    flat(toc)
    print("\nEPUB extraction is HTML-based: each top-level TOC entry -> one file; "
          "h1-h6 -> headings, p -> paragraphs, ul/ol -> lists, img -> figures, "
          "table -> markdown table. Verify chapter splitting on first run.")


def _title_key(t):
    return re.sub(r"^(chapter|appendix|part)\s+[\dA-Za-z]+\.?\s*", "",
                  re.sub(r"^[\dA-Za-z]+\.\s*", "", norm(t).lower())).strip()


def _html_to_md(soup_el, BS, imgmap, fig_counter, chapter_title=""):
    """Convert a BeautifulSoup element tree to markdown lines."""
    out = []
    from bs4 import NavigableString, Tag
    tkey = _title_key(chapter_title)
    def text_of(el):
        return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip()

    def _raw_lines(el):
        # Collect text preserving <br> as newlines and \xa0 as spaces; drop the
        # whitespace-only NavigableStrings that come from HTML source indentation.
        parts = []
        for d in el.descendants:
            if isinstance(d, NavigableString):
                s = str(d)
                if s.strip() == "" and "\xa0" not in s:
                    continue
                parts.append(s.replace("\xa0", " "))
            elif isinstance(d, Tag) and d.name == "br":
                parts.append("\n")
        return "".join(parts)

    def is_code_bq(el):
        # calibre renders code listings as <blockquote> full of <tt> spans with
        # <br> line breaks; callouts/sidebars are <blockquote> with little/no <tt>.
        tt = sum(len(t.get_text()) for t in el.find_all("tt"))
        tot = len(el.get_text(strip=True)) or 1
        ratio = tt / tot
        return ratio > 0.9 or (ratio > 0.6 and el.find("br") is not None)

    def emit_blockquote_run(run):
        run = [bq for bq in run if bq.get_text(strip=True)]
        if not run:
            return
        if any(is_code_bq(bq) for bq in run):
            code = "\n".join(_raw_lines(bq).strip("\n") for bq in run)
            code = re.sub(r"\n{3,}", "\n\n", code).strip("\n")
            lang = "python" if re.search(
                r"\b(def|class|import|from|return|async|await|self|yield|lambda)\b", code
            ) else ""
            out.append("\n```" + lang)
            out.append(code)
            out.append("```\n")
        else:
            lines = []
            for bq in run:
                for ln in _raw_lines(bq).split("\n"):
                    ln = re.sub(r"\s+", " ", ln).strip()
                    if ln:
                        lines.append(ln)
            if lines:
                out.append("")
                out.extend("> " + ln for ln in lines)
                out.append("")

    def walk(el):
        children = [c for c in el.children]
        i = 0
        while i < len(children):
            ch = children[i]
            if isinstance(ch, NavigableString):
                i += 1
                continue
            name = ch.name
            if name == "blockquote":
                run = [ch]
                j = i + 1
                while j < len(children):
                    nxt = children[j]
                    if isinstance(nxt, NavigableString) and nxt.strip() == "":
                        j += 1
                        continue
                    if isinstance(nxt, Tag) and nxt.name == "blockquote":
                        run.append(nxt)
                        j += 1
                        continue
                    break
                emit_blockquote_run(run)
                i = j
                continue
            if name in ("h1", "h2", "h3", "h4", "h5", "h6"):
                lvl = int(name[1])
                t = text_of(ch)
                if t and _title_key(t) == tkey and tkey:
                    i += 1
                    continue  # skip heading that duplicates the chapter title
                if t:
                    out.append("\n" + "#" * lvl + " " + t + "\n")
            elif name == "p":
                t = text_of(ch)
                if t:
                    out.append(t + "\n")
                # images are often wrapped in <p><img/></p>; emit them too
                for im in ch.find_all("img"):
                    src = im.get("src", "")
                    key = os.path.basename(src.split("?")[0])
                    if key in imgmap:
                        fig_counter[0] += 1
                        out.append(f"\n![figure {fig_counter[0]}](../images/{imgmap[key]})\n")
            elif name in ("ul", "ol"):
                for li in ch.find_all("li", recursive=False):
                    out.append("- " + text_of(li))
                out.append("")
            elif name == "table":
                rows = []
                for tr in ch.find_all("tr"):
                    cells = [text_of(c) for c in tr.find_all(["td", "th"])]
                    if cells:
                        rows.append(cells)
                if rows:
                    w = max(len(r) for r in rows)
                    rows = [r + [""] * (w - len(r)) for r in rows]
                    out.append("\n| " + " | ".join(rows[0]) + " |")
                    out.append("|" + "|".join([" --- "] * w) + "|")
                    for r in rows[1:]:
                        out.append("| " + " | ".join(r) + " |")
                    out.append("")
            elif name == "img":
                src = ch.get("src", "")
                key = os.path.basename(src.split("?")[0])
                if key in imgmap:
                    fig_counter[0] += 1
                    fn = imgmap[key]
                    out.append(f"\n![figure {fig_counter[0]}](../images/{fn})\n")
            elif name in ("figure",):
                walk(ch)
                cap = ch.find("figcaption")
                if cap:
                    out.append("*" + text_of(cap) + "*\n")
            else:
                walk(ch)
            i += 1
    walk(soup_el)
    return out


def extract_epub(path, out, skip):
    book, ebooklib, BS = _epub_load(path)
    os.makedirs(f"{out}/en", exist_ok=True)
    os.makedirs(f"{out}/zh", exist_ok=True)
    os.makedirs(f"{out}/images", exist_ok=True)
    # dump images, remember basename -> saved filename
    imgmap = {}
    for im in book.get_items_of_type(ebooklib.ITEM_IMAGE):
        base = os.path.basename(im.get_name())
        with open(f"{out}/images/{base}", "wb") as f:
            f.write(im.get_content())
        imgmap[base] = base
    # content docs keyed by href (filename without anchor)
    docs = {}
    for it in book.get_items_of_type(ebooklib.ITEM_DOCUMENT):
        docs[os.path.basename(it.get_name())] = it.get_content()

    # flatten TOC to top-level units: (title, href-file)
    units = []
    def collect(t):
        for e in t:
            link, kids = (e[0], e[1]) if isinstance(e, tuple) else (e, [])
            title = norm(getattr(link, "title", "") or "")
            href = os.path.basename((getattr(link, "href", "") or "").split("#")[0])
            if title and href:
                units.append((title, href))
    collect(book.toc)
    skip_set = {s.strip().lower() for s in skip}

    # group consecutive TOC entries that share a file; one file per unique href in order
    seen, ordered = set(), []
    for title, href in units:
        if href not in seen and title.lower() not in skip_set:
            seen.add(href)
            ordered.append((title, href))

    written = []
    for idx, (title, href) in enumerate(ordered):
        html = docs.get(href)
        if not html:
            continue
        soup = BS(html, "html.parser")
        # drop footnote-reference superscripts / noteref anchors before extraction
        for sup in soup.find_all("sup"):
            sup.decompose()
        for a in soup.find_all("a"):
            cls = " ".join(a.get("class", []))
            if "footnote" in cls or "noteref" in cls or a.get("epub:type") == "noteref":
                a.decompose()
        body = soup.body or soup
        fig_counter = [0]
        lines = _html_to_md(body, BS, imgmap, fig_counter, title)
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40] or f"sec{idx}"
        fn = f"{idx:02d}-{slug}"
        md = f"# {title}\n\n" + re.sub(r"\n{3,}", "\n\n", "\n".join(lines))
        with open(f"{out}/en/{fn}.md", "w") as f:
            f.write(md)
        written.append((fn, title))
    return written


def write_book_json(out, source, fmt, params):
    cfg = {"source": os.path.abspath(source), "format": fmt, "params": params}
    json.dump(cfg, open(f"{out}/book.json", "w"), ensure_ascii=False, indent=2)


# ====================== CLI ======================
def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    pi = sub.add_parser("inspect"); pi.add_argument("src", nargs="?")
    pe = sub.add_parser("extract")
    pe.add_argument("src", nargs="?")
    pe.add_argument("--out", required=True)
    pe.add_argument("--unit-level", type=int, default=2)
    pe.add_argument("--unit-regex", default="",
                    help='only level entries matching this become files, '
                         r'e.g. "^Chapter \d+"')
    pe.add_argument("--extra-units", default="Introduction,Appendix,Preface")
    pe.add_argument("--skip", default="Index,EULA,Title Page,Copyright Page,Table of Contents")
    pe.add_argument("--heading-sizes", default="")
    pe.add_argument("--caption", default="FIGURE")
    a = ap.parse_args()
    if a.cmd == "inspect":
        inspect(find_source(a.src)); return

    src = find_source(a.src)
    if src.lower().endswith(".epub"):
        written = extract_epub(src, a.out, a.skip.split(","))
        write_book_json(a.out, src, "epub", {"skip": a.skip})
        print(f"[EPUB] wrote {len(written)} files to {a.out}/en/")
        print("Verify chapter splitting & figures, then translate en/ -> zh/.")
        return

    doc = fitz.open(src)
    toc = doc.get_toc()
    if not toc:
        sys.exit("No outline in PDF; manual boundaries needed (see CLAUDE.md).")
    hs = ([int(x) for x in a.heading_sizes.split(",")] if a.heading_sizes
          else body_and_heading_sizes(doc, int(doc.page_count*0.1), int(doc.page_count*0.9))[1])
    written, figs = build(doc, toc, a.unit_level, a.unit_regex,
                          a.extra_units.split(","), a.skip.split(","),
                          hs, a.caption, a.out)
    write_book_json(a.out, src, "pdf", {
        "unit_level": a.unit_level, "unit_regex": a.unit_regex,
        "extra_units": a.extra_units, "skip": a.skip,
        "heading_sizes": hs, "caption": a.caption})
    print(f"heading sizes used: {hs} -> H2,H3,H4")
    print(f"wrote {len(written)} files to {a.out}/en/ ; figures: {sorted(figs)}")
    verify(doc, toc, a.unit_level, written, a.out)


if __name__ == "__main__":
    main()

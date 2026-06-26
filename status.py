#!/usr/bin/env python3
"""State scan for the translation workshop. Run on the "翻译" command to see
what's available and what's in progress, then ask the user which book to do.

  python3 status.py

Reports, per book:
  - sources/ originals not yet started
  - books/<slug>/ in progress  (zh chapters done / en chapters total)
  - books/<slug>/ complete
Resume rule: next chapter = first en/*.md whose zh/ counterpart is missing.
"""
import os, json, glob

SRC_EXT = (".pdf", ".epub")


def book_state(d):
    en = sorted(os.path.basename(f) for f in glob.glob(f"{d}/en/*.md"))
    zh = {os.path.basename(f) for f in glob.glob(f"{d}/zh/*.md")}
    todo = [f for f in en if f not in zh]
    cfg = {}
    if os.path.isfile(f"{d}/book.json"):
        cfg = json.load(open(f"{d}/book.json"))
    return en, zh, todo, cfg


def main():
    srcs = sorted(f for f in glob.glob("sources/*") if f.lower().endswith(SRC_EXT))
    books = sorted(d for d in glob.glob("books/*") if os.path.isdir(d))
    started_src = {os.path.abspath(json.load(open(f"{d}/book.json")).get("source", ""))
                   for d in books if os.path.isfile(f"{d}/book.json")}

    print("== SOURCES (in sources/) ==")
    new = [s for s in srcs if os.path.abspath(s) not in started_src]
    for s in new:
        print(f"  [new]  {s}")
    if not new:
        print("  (none new — all started, or sources/ empty)")

    print("\n== BOOKS (in books/) ==")
    if not books:
        print("  (none yet)")
    for d in books:
        en, zh, todo, cfg = book_state(d)
        if not en:
            print(f"  {d}  — extracted? no en/*.md yet")
        elif todo:
            nxt = todo[0]
            print(f"  [IN PROGRESS] {d}  {len(zh)}/{len(en)} chapters; "
                  f"next: en/{nxt}")
        else:
            print(f"  [DONE] {d}  {len(en)}/{len(en)} chapters")

    print("\nNext: ask the user which to translate (new source -> extract+translate; "
          "in-progress -> resume at the 'next' chapter).")


if __name__ == "__main__":
    main()

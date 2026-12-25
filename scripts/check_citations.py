#!/usr/bin/env python3
"""Citation check (PLAN_AI_TOOLING_2026-12, F1): do the cited sources resolve?

Offline and stdlib only; it reads files and edits none (a `.bib` file is the
owner's, a tool never rewrites it). It prints a report and exits 1 when a
*gating* check fails.

Gating:
  1. every key cited by `\\cite`, `\\citep`, `\\citet`... in a `.tex` file under `docs/preprint/`
     (a `\\cite` may span lines) is an entry of `docs/preprint/references.bib`;
  2. every reference listed in THEORY.md's "## 11. Références" section (author
     surname and year) has an entry in `docs/research/bibliography.bib` whose
     author field names that surname (as a whole word, every author of the entry) and whose year
     matches; a bullet whose format is not recognised is listed, never skipped silently;
  3. no `.bib` file defines the same key twice.

Advisory (printed, never fails the check):
  - an `Author (YYYY)` / `Author, YYYY` mention in THEORY.md's body with no matching
    reference in section 11. THEORY.md cites by prose, not by key, so this is a heuristic
    and picks up things that are not citations (an event, a place): read it, do not trust it;
  - entries of `bibliography.bib` that section 11 does not list.

What it does not do: it does not check that a DOI or a title is real, nor that a quoted
claim is in the source. It checks that the names the repository uses resolve to something.

Usage: python3 scripts/check_citations.py [--root DIR]
"""
from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

THEORY = "THEORY.md"
RESEARCH_BIB = "docs/research/bibliography.bib"
PREPRINT_DIR = "docs/preprint"
PREPRINT_BIB = "docs/preprint/references.bib"
REFS_HEADING = re.compile(r"^## 11\.\s", re.MULTILINE)

_ENTRY = re.compile(r"^@(\w+)\s*\{\s*([^,\s]+)\s*,", re.MULTILINE)
_CITE = re.compile(r"\\(?:[A-Za-z]*cite[A-Za-z]*)\*?(?:\s*\[[^\]]*\]){0,2}\s*\{([^}]*)\}")  # \s spans lines
_LISTED = re.compile(r"^- \*\*(.+?)\*\*\s*\((\d{4})[a-z]?\)", re.MULTILINE)
_MENTION = re.compile(r"\b([A-ZÀ-Ý][A-Za-zÀ-ÿ'’\-]{2,})(?: et al\.)?(?:,| \()\s?\(?(\d{4})[a-z]?\)?")


@dataclass
class BibEntry:
    key: str
    kind: str
    author: str
    year: str


@dataclass
class Report:
    gating: list[str] = field(default_factory=list)
    advisory: list[str] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)


def fold(text: str) -> str:
    """Lowercase, accents and braces removed: `{Phragm\\'en}` and `Phragmén` compare equal enough."""
    text = re.sub(r"\\['`^\"~=.]\{?(\w)\}?", r"\1", text)
    text = unicodedata.normalize("NFKD", text)
    return re.sub(r"[^a-z]", "", text.encode("ascii", "ignore").decode().lower())


def _value(body: str, i: int) -> tuple[str, int]:
    """The value starting at body[i] (braced, quoted or bare) and the index after it."""
    if i >= len(body):
        return "", i
    if body[i] == "{":
        depth, j = 0, i
        while j < len(body):
            depth += {"{": 1, "}": -1}.get(body[j], 0)
            j += 1
            if depth == 0:
                break
        return body[i + 1:j - 1], j
    if body[i] == '"':
        j = i + 1
        while j < len(body) and body[j] != '"':
            j += 2 if body[j] == "\\" else 1
        return body[i + 1:j], j + 1
    m = re.match(r"[^,\s}]*", body[i:])
    end = i + (m.end() if m else 0)
    return body[i:end], end


_FIELD_START = re.compile(r"\s*(\w+)\s*=\s*")


def fields_of(body: str) -> dict[str, str]:
    """The top-level `name = value` fields of an entry body, so text inside a title never reads as a field."""
    out: dict[str, str] = {}
    i = 0
    while True:
        m = _FIELD_START.match(body, i)
        if not m:
            nxt = body.find(",", i)
            if nxt == -1:
                return out
            i = nxt + 1
            continue
        value, i = _value(body, m.end())
        out.setdefault(m.group(1).lower(), value)
        nxt = body.find(",", i)
        if nxt == -1:
            return out
        i = nxt + 1


def parse_bib(text: str) -> list[BibEntry]:
    starts = [m for m in _ENTRY.finditer(text) if m.group(1).lower() not in {"comment", "string", "preamble"}]
    out = []
    for n, m in enumerate(starts):
        end = starts[n + 1].start() if n + 1 < len(starts) else len(text)
        body = text[m.end():end]
        f = fields_of(body)
        out.append(BibEntry(m.group(2), m.group(1).lower(), f.get("author") or f.get("editor", ""),
                            re.sub(r"\D", "", f.get("year", ""))[:4]))
    return out


def duplicate_keys(entries: list[BibEntry]) -> list[str]:
    seen: set[str] = set()
    dups = []
    for e in entries:
        if e.key in seen and e.key not in dups:
            dups.append(e.key)
        seen.add(e.key)
    return dups


def cited_keys(tex: str) -> dict[str, int]:
    """Keys cited in LaTeX source (comments ignored; a command may span lines), with the line of the first use."""
    text = "\n".join(re.sub(r"(?<!\\)%.*", "", line) for line in tex.splitlines())
    found: dict[str, int] = {}
    for m in _CITE.finditer(text):
        lineno = text.count("\n", 0, m.start()) + 1
        for key in (k.strip() for k in m.group(1).split(",")):
            if key and key != "*":
                found.setdefault(key, lineno)
    return found


def split_theory(text: str) -> tuple[str, str]:
    m = REFS_HEADING.search(text)
    return (text[:m.start()], text[m.start():]) if m else (text, "")


def listed_references(section: str) -> list[tuple[list[str], str, str]]:
    """(surnames, year, raw author text) for each `- **Surname, I.** (YYYY)` bullet of section 11."""
    out = []
    for m in _LISTED.finditer(section):
        raw = m.group(1)
        names = [p.split(",")[0].strip() for p in re.split(r"\s*(?:&|\band\b)\s*", re.sub(r"\s*\bet al\.?", "", raw))]
        names = [n for n in names if n]
        if names:
            out.append((names, m.group(2), raw))
    return out


def unparsed_bullets(section: str) -> list[str]:
    """Bold bullets of section 11 that carry no `(YYYY)` right after the authors: not checked, so listed."""
    return [ln.strip() for ln in section.splitlines() if ln.startswith("- **") and not _LISTED.match(ln)]


def author_words(author: str) -> set[str]:
    """Folded whole words of a bib author field."""
    return {w for w in (fold(x) for x in re.split(r"[\s,&\-]+|\band\b", author)) if w}


def resolves(surnames: list[str], year: str, entries: list[BibEntry]) -> bool:
    """An entry of that year whose author field has every surname as a whole word."""
    wanted = [{w for w in (fold(x) for x in re.split(r"[\s\-]+", n)) if w} for n in surnames]
    return any(e.year == year and all(w and w <= author_words(e.author) for w in wanted) for e in entries)


def first_surname(author: str) -> str:
    """Surname of the first author, in `Last, First` or `First Last` order."""
    first = re.split(r"\band\b", author)[0].strip()
    return first.split(",")[0].strip() if "," in first else (first.split()[-1] if first.split() else "")


def mentions(body: str) -> list[tuple[str, str, int]]:
    out = []
    for lineno, line in enumerate(body.splitlines(), 1):
        for m in _MENTION.finditer(line):
            out.append((m.group(1), m.group(2), lineno))
    return out


def run(root: Path) -> Report:
    rep = Report()

    def read(rel: str) -> str | None:
        p = root / rel
        if not p.is_file():
            rep.gating.append(f"{rel}: file not found")
            return None
        return p.read_text(encoding="utf-8")

    preprint_bib = read(PREPRINT_BIB)
    research_bib = read(RESEARCH_BIB)
    theory = read(THEORY)

    pre_entries = parse_bib(preprint_bib) if preprint_bib is not None else []
    res_entries = parse_bib(research_bib) if research_bib is not None else []
    for name, entries in ((PREPRINT_BIB, pre_entries), (RESEARCH_BIB, res_entries)):
        for key in duplicate_keys(entries):
            rep.gating.append(f"{name}: key '{key}' is defined more than once")

    # 1. The preprint's \cite keys.
    keys = {e.key for e in pre_entries}
    cited: dict[str, tuple[str, int]] = {}
    texes = sorted((root / PREPRINT_DIR).rglob("*.tex"))
    if not texes:
        rep.gating.append(f"{PREPRINT_DIR}: no .tex file found, so no \\cite key was checked")
    for tex in texes:
        for key, lineno in cited_keys(tex.read_text(encoding="utf-8")).items():
            cited.setdefault(key, (tex.relative_to(root).as_posix(), lineno))
    for key, (where, lineno) in sorted(cited.items()):
        if key not in keys:
            rep.gating.append(f"{where}:{lineno}: cites '{key}', which is not in {PREPRINT_BIB}")
    rep.counts["preprint keys cited"] = len(cited)
    rep.counts["preprint bib entries"] = len(pre_entries)

    # 2. THEORY.md section 11 against the research bibliography.
    if theory is not None:
        body, section = split_theory(theory)
        if not section:
            rep.gating.append(f"{THEORY}: no '## 11.' references section found")
        listed = listed_references(section)
        if section and not listed:
            rep.gating.append(f"{THEORY} section 11: no reference of the form '- **Author, I.** (YYYY)' was read: format changed?")
        for bullet in unparsed_bullets(section):
            rep.advisory.append(f"{THEORY} section 11: not checked (no '(YYYY)' after the authors): {bullet[:80]}")
        for names, year, raw in listed:
            if not resolves(names, year, res_entries):
                rep.gating.append(f"{THEORY} section 11: '{raw}' ({year}) has no entry in {RESEARCH_BIB}")
        rep.counts["THEORY section 11 references"] = len(listed)
        rep.counts["research bib entries"] = len(res_entries)

        # Advisory: prose mentions that section 11 does not list, and bib entries it does not list.
        known = {(fold(n), y) for names, y, _ in listed for n in names}
        seen: set[tuple[str, str]] = set()
        for surname, year, lineno in mentions(body):
            tag = (fold(surname), year)
            parts = [fold(p) for p in surname.split("-") if fold(p)]  # `Balinski-Young 1982`
            if tag in known or tag in seen or (parts and all((p, year) in known for p in parts)):
                continue
            seen.add(tag)
            rep.advisory.append(f"{THEORY}:{lineno}: '{surname} {year}' is not in section 11 (a citation or not: read it)")
        for e in res_entries:
            if (fold(first_surname(e.author)), e.year) not in known:
                rep.advisory.append(f"{RESEARCH_BIB}: '{e.key}' is not listed in {THEORY} section 11")
    return rep


def render(rep: Report) -> str:
    lines = ["Citation check"]
    lines += [f"  {k}: {v}" for k, v in rep.counts.items()]
    lines.append(f"\nUnresolved (gating): {len(rep.gating)}")
    lines += [f"  - {m}" for m in rep.gating]
    lines.append(f"\nFor the owner to read (advisory): {len(rep.advisory)}")
    lines += [f"  - {m}" for m in rep.advisory]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = ap.parse_args(argv)
    rep = run(args.root)
    print(render(rep))
    return 1 if rep.gating else 0


if __name__ == "__main__":
    sys.exit(main())

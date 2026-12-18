"""Tests for the citation check (stdlib unittest, throwaway directories).

Run: python3 -m unittest discover -s scripts/tests -p 'test_check_citations.py' -v
"""
from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import check_citations as cc  # noqa: E402

RESEARCH = """\
% comment
@book{arrow1951,
  author = {Arrow, Kenneth J.},
  title  = {Social Choice and Individual Values},
  year   = {1951}
}
@article{phragmen1894,
  author  = {Phragm{\\'e}n, Edvard},
  title   = "Sur une m{\\'e}thode",
  year    = 1894
}
@article{balinski_young1982,
  author = {Balinski, Michel and Young, H. Peyton},
  year   = {1982}
}
"""
PREPRINT = """\
@inproceedings{park2023generative, author = {Park, Joon Sung}, year = {2023}}
@article{argyle2023outofone, author = {Argyle, Lisa}, year = {2023}}
"""
THEORY = """\
# Theory
Arrow (1951) shows it. Later, Phragmén, 1894 and Brexit (2016) are mentioned; so is Condorcet (1785).

## 11. Références

### Ouvrages
- **Arrow, K.J.** (1951). *Social Choice*. Yale.
- **Balinski, M. & Young, H.P.** (1982). *Fair Representation*. Yale.
- **Phragmén, E.** (1894). "Sur une méthode".
"""
TEX = r"""\documentclass{article}
% \citep{commented_out}
Text \citep{park2023generative} and \citet[p.~3]{argyle2023outofone,park2023generative}.
"""


def tree() -> Path:
    root = Path(tempfile.mkdtemp())
    for rel, text in {
        "THEORY.md": THEORY,
        "docs/research/bibliography.bib": RESEARCH,
        "docs/preprint/references.bib": PREPRINT,
        "docs/preprint/main.tex": TEX,
    }.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return root


class Parsing(unittest.TestCase):
    def test_bib_fields_in_braces_quotes_and_bare(self):
        got = {e.key: (e.author, e.year) for e in cc.parse_bib(RESEARCH)}
        self.assertEqual(got["arrow1951"], ("Arrow, Kenneth J.", "1951"))
        self.assertEqual(got["phragmen1894"][1], "1894")
        self.assertEqual(len(got), 3)

    def test_cite_keys_with_options_lists_and_comments(self):
        got = cc.cited_keys(TEX)
        self.assertEqual(set(got), {"park2023generative", "argyle2023outofone"})
        self.assertEqual(got["park2023generative"], 3)

    def test_listed_references_split_authors_on_and_sign(self):
        listed = cc.listed_references(THEORY.split("## 11.")[1])
        self.assertEqual([(n, y) for n, y, _ in listed],
                         [(["Arrow"], "1951"), (["Balinski", "Young"], "1982"), (["Phragmén"], "1894")])

    def test_accents_and_latex_accents_compare_equal(self):
        self.assertEqual(cc.fold("Phragmén"), cc.fold("Phragm{\\'e}n"))

    def test_duplicate_keys(self):
        entries = cc.parse_bib("@book{a, year={1}}\n@book{b, year={2}}\n@book{a, year={3}}\n")
        self.assertEqual(cc.duplicate_keys(entries), ["a"])


class Run(unittest.TestCase):
    def test_clean_tree_passes_and_advisory_names_the_unlisted_mentions(self):
        rep = cc.run(tree())
        self.assertEqual(rep.gating, [])
        text = "\n".join(rep.advisory)
        self.assertIn("Brexit 2016", text)
        self.assertIn("Condorcet 1785", text)
        self.assertNotIn("Arrow 1951", text)
        self.assertNotIn("Phragmén 1894", text)  # accents folded: listed in section 11

    def test_cited_key_missing_from_the_preprint_bib_is_gating_with_its_line(self):
        root = tree()
        (root / "docs/preprint/extra.tex").write_text("\n\\citep{ghost2030}\n", encoding="utf-8")
        rep = cc.run(root)
        self.assertEqual(len(rep.gating), 1)
        self.assertIn("extra.tex:2", rep.gating[0])
        self.assertIn("ghost2030", rep.gating[0])

    def test_section_11_reference_without_a_bib_entry_is_gating(self):
        root = tree()
        (root / "THEORY.md").write_text(THEORY + '- **Geanakoplos, J.** (2005). "Three Brief Proofs".\n',
                                        encoding="utf-8")
        rep = cc.run(root)
        self.assertEqual(len(rep.gating), 1)
        self.assertIn("Geanakoplos", rep.gating[0])

    def test_same_surname_wrong_year_does_not_resolve(self):
        root = tree()
        (root / "THEORY.md").write_text(THEORY.replace("Arrow, K.J.** (1951)", "Arrow, K.J.** (1963)"),
                                        encoding="utf-8")
        self.assertEqual(len(cc.run(root).gating), 1)

    def test_duplicate_key_is_gating(self):
        root = tree()
        (root / "docs/research/bibliography.bib").write_text(
            RESEARCH + RESEARCH.split("@article")[0], encoding="utf-8")
        self.assertTrue(any("more than once" in m for m in cc.run(root).gating))

    def test_missing_file_is_gating_not_a_crash(self):
        root = tree()
        (root / "docs/research/bibliography.bib").unlink()
        self.assertTrue(any("not found" in m for m in cc.run(root).gating))

    def test_theory_without_a_references_section_is_gating(self):
        root = tree()
        (root / "THEORY.md").write_text("# Theory\nno references\n", encoding="utf-8")
        self.assertTrue(any("no '## 11.'" in m for m in cc.run(root).gating))

    def test_bib_files_are_never_written(self):
        root = tree()
        before = {p: p.read_bytes() for p in root.rglob("*.bib")}
        cc.run(root)
        self.assertEqual(before, {p: p.read_bytes() for p in root.rglob("*.bib")})


class Main(unittest.TestCase):
    def test_exit_code_follows_the_gating_list(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cc.main(["--root", str(tree())]), 0)
            root = tree()
            (root / "docs/preprint/main.tex").write_text("\\citep{ghost}", encoding="utf-8")
            self.assertEqual(cc.main(["--root", str(root)]), 1)

    def test_the_real_repository_has_no_unresolved_citation(self):
        self.assertEqual(cc.run(Path(__file__).resolve().parents[2]).gating, [])


if __name__ == "__main__":
    unittest.main()

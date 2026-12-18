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


class Hardening(unittest.TestCase):
    def test_cite_split_over_lines_is_read(self):
        got = cc.cited_keys("see \\citep{a,\n b} and \\citep[see][]\n{c} then \\citep{d}")
        self.assertEqual(got, {"a": 1, "b": 1, "c": 2, "d": 3})

    def test_a_short_surname_is_not_found_inside_a_longer_one(self):
        hansen = [cc.BibEntry("hansen1999", "article", "Hansen, Bob", "1999")]
        self.assertFalse(cc.resolves(["Sen"], "1999", hansen))
        self.assertTrue(cc.resolves(["Hansen"], "1999", hansen))

    def test_every_author_of_an_entry_must_be_in_the_bib(self):
        only_balinski = [cc.BibEntry("b", "book", "Balinski, Michel", "1982")]
        self.assertFalse(cc.resolves(["Balinski", "Young"], "1982", only_balinski))

    def test_first_last_author_order_resolves(self):
        e = [cc.BibEntry("x", "book", "Michel Balinski and H. Peyton Young", "1982")]
        self.assertTrue(cc.resolves(["Balinski", "Young"], "1982", e))
        self.assertEqual(cc.first_surname("Michel Balinski and H. Peyton Young"), "Balinski")
        self.assertEqual(cc.first_surname("Balinski, Michel and Young, H."), "Balinski")

    def test_et_al_and_hyphenated_surnames_resolve(self):
        listed = cc.listed_references("- **Iyengar, S. et al.** (2019). x\n- **Brill, M. & Schmidt-Kraepelin, U.** (2026). y\n")
        self.assertEqual([n for n, _, _ in listed], [["Iyengar"], ["Brill", "Schmidt-Kraepelin"]])
        bib = [cc.BibEntry("i", "article", "Iyengar, Shanto and others", "2019"),
               cc.BibEntry("b", "misc", "Brill, Markus and Schmidt-Kraepelin, Ulrike", "2026")]
        self.assertTrue(cc.resolves(["Iyengar"], "2019", bib))
        self.assertTrue(cc.resolves(["Brill", "Schmidt-Kraepelin"], "2026", bib))

    def test_text_inside_a_title_is_not_a_field(self):
        e = cc.parse_bib("@article{k, title = {A note on author = Someone Else, year = 1900}, author = {Real, Ann}, year = {2001}}")
        self.assertEqual((e[0].author, e[0].year), ("Real, Ann", "2001"))

    def test_hyphenated_compound_name_matches_its_two_listed_authors(self):
        root = tree()
        (root / "THEORY.md").write_text(THEORY.replace("Arrow (1951) shows", "Balinski-Young (1982) shows"),
                                        encoding="utf-8")
        self.assertNotIn("Balinski-Young", "\n".join(cc.run(root).advisory))

    def test_bullets_without_a_year_are_listed_not_skipped(self):
        root = tree()
        (root / "THEORY.md").write_text(THEORY + "- **MGGG** (Algorithmic redistricting) : mggg.org\n", encoding="utf-8")
        rep = cc.run(root)
        self.assertTrue(any("MGGG" in m and "not checked" in m for m in rep.advisory))

    def test_a_section_11_in_a_format_nothing_parses_is_gating(self):
        root = tree()
        (root / "THEORY.md").write_text("# T\n\n## 11. Références\n\n- Arrow 1951 Social Choice\n", encoding="utf-8")
        self.assertTrue(any("format changed" in m for m in cc.run(root).gating))

    def test_no_tex_file_is_gating_and_nested_ones_are_read(self):
        root = tree()
        (root / "docs/preprint/main.tex").unlink()
        self.assertTrue(any("no .tex file" in m for m in cc.run(root).gating))
        nested = root / "docs/preprint/sections/intro.tex"
        nested.parent.mkdir()
        nested.write_text("\\citep{ghost}", encoding="utf-8")
        self.assertTrue(any("sections/intro.tex" in m for m in cc.run(root).gating))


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


if __name__ == "__main__":
    unittest.main()

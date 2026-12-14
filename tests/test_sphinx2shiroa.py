"""Unit tests for sphinx2shiroa."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))

from sphinx2shiroa.converter import convert_sphinx
from sphinx2shiroa.toctree import parse_toctree_entries
from sphinx2shiroa.typst_emit import latex_to_typst_math


class TestSphinx2Shiroa(unittest.TestCase):
    def test_latex_to_typst_math(self) -> None:
        self.assertEqual(latex_to_typst_math(r"\frac{a + b}{c}"), "frac(a + b, c)")
        self.assertIn("RR", latex_to_typst_math(r"\mathbb{R}"))
        self.assertIn("forall", latex_to_typst_math(r"\forall x \in \mathbb{N}"))

    def test_end_to_end_sphinx_to_shiroa(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "source"
            (src / "C01").mkdir(parents=True)
            (src / "conf.py").write_text(
                'project = "Sample Sphinx Book"\nauthor = "Alice, Bob"\n',
                encoding="utf-8",
            )
            (src / "index.rst").write_text(
                "Sample Sphinx Book\n==================\n\n.. toctree::\n   :numbered:\n\n   C01\n",
                encoding="utf-8",
            )
            (src / "C01.rst").write_text(
                ".. _chap_one:\n\nChapter One\n===========\n\nIntro text with :math:`a \\le b`.\n\n.. include:: C01/S01.inc\n",
                encoding="utf-8",
            )
            (src / "C01" / "S01.inc").write_text(
                "Section One\n-----------\n\nSee :numref:`chap_one`.\n\n.. index:: lean\n\n.. code-block:: lean\n\n   #check Nat\n",
                encoding="utf-8",
            )

            entries = parse_toctree_entries(src / "index.rst")
            self.assertEqual(len(entries), 1)
            self.assertTrue(entries[0].numbered)
            self.assertEqual(len(entries[0].includes), 1)

            out_dir = root / "out"
            convert_sphinx(src, out_dir, repository="https://example.com/repo")

            self.assertTrue((out_dir / "book.typ").exists())
            self.assertTrue((out_dir / "templates" / "page.typ").exists())
            self.assertTrue((out_dir / "chapters" / "c01.typ").exists())
            self.assertTrue((out_dir / "chapters" / "c01" / "s01.typ").exists())

            book_txt = (out_dir / "book.typ").read_text(encoding="utf-8")
            self.assertIn('title: "Sample Sphinx Book"', book_txt)
            self.assertNotIn("= 1. Chapter One", book_txt)
            self.assertIn('- #chapter("chapters/c01.typ")[1\\. Chapter One]', book_txt)
            self.assertNotIn("s01.typ", book_txt)

            chap_txt = (out_dir / "chapters" / "c01.typ").read_text(encoding="utf-8")
            self.assertIn('#include "c01/s01.typ"', chap_txt)

            sec_txt = (out_dir / "chapters" / "c01" / "s01.typ").read_text(encoding="utf-8")
            self.assertNotIn("book-page.with", sec_txt)
            self.assertIn("= 1.1. Section One", sec_txt)
            self.assertIn('#cross-link("/chapters/c01.typ")[chap one]', sec_txt)
            self.assertIn("```lean\n#check Nat\n```", sec_txt)


if __name__ == "__main__":
    unittest.main()

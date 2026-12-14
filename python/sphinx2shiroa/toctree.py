"""Parse Sphinx `index.rst` toctree and chapter `.. include::` directives."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

_TOCTREE_RE = re.compile(r"^\.\.\s+toctree::\s*$")
_INCLUDE_RE = re.compile(r"^\.\.\s+include::\s+(.+?)\s*$")
_LABEL_RE = re.compile(r"^\.\.\s+_([A-Za-z0-9_.:-]+):\s*$")
_OPTION_RE = re.compile(r"^\s+:([A-Za-z0-9_-]+):(.*)$")


@dataclass
class TocEntry:
    docname: str
    path: Path
    numbered: bool = False
    includes: list[Path] = field(default_factory=list)


def slugify(name: str) -> str:
    """Normalize a Sphinx docname or stem into a clean kebab-case filename slug."""
    s = name.strip().lower().replace("_", "-")
    s = re.sub(r"[^a-z0-9-]+", "-", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s or "section"


def parse_toctree_entries(index_rst: Path, suffix: str = ".rst") -> list[TocEntry]:
    """Extract ordered document entries from `.. toctree::` blocks in `index.rst`."""
    lines = index_rst.read_text(encoding="utf-8").splitlines()
    entries: list[TocEntry] = []
    seen: set[str] = set()

    in_toctree = False
    is_hidden = False
    is_numbered = False
    toctree_indent = 0

    for line in lines:
        stripped = line.strip()
        if not in_toctree:
            if _TOCTREE_RE.match(stripped):
                in_toctree = True
                is_hidden = False
                is_numbered = False
                toctree_indent = len(line) - len(line.lstrip())
            continue

        if not stripped:
            continue

        cur_indent = len(line) - len(line.lstrip())
        if cur_indent <= toctree_indent:
            in_toctree = False
            if _TOCTREE_RE.match(stripped):
                in_toctree = True
                is_hidden = False
                is_numbered = False
                toctree_indent = cur_indent
            continue

        m_opt = _OPTION_RE.match(line)
        if m_opt:
            opt_name = m_opt.group(1)
            if opt_name == "hidden":
                is_hidden = True
            elif opt_name == "numbered":
                is_numbered = True
            continue

        if is_hidden:
            continue

        m_alias = re.match(r"^.+<([^>]+)>$", stripped)
        docname = m_alias.group(1).strip() if m_alias else stripped
        if docname in seen or docname.lower() == "genindex":
            continue

        doc_path = index_rst.parent / f"{docname}{suffix}"
        if not doc_path.exists():
            doc_path = index_rst.parent / docname
        if doc_path.is_file():
            seen.add(docname)
            includes = extract_includes(doc_path)
            entries.append(
                TocEntry(docname=docname, path=doc_path, numbered=is_numbered, includes=includes)
            )

    return entries


def extract_includes(rst_file: Path) -> list[Path]:
    """Return ordered `.. include::` paths inside `rst_file`."""
    includes: list[Path] = []
    for line in rst_file.read_text(encoding="utf-8").splitlines():
        m = _INCLUDE_RE.match(line.strip())
        if m:
            inc_path = (rst_file.parent / m.group(1).strip()).resolve()
            if inc_path.is_file():
                includes.append(inc_path)
    return includes


def extract_first_heading(rst_text: str) -> str | None:
    """Extract the first RST underlined heading title from `rst_text`."""
    lines = rst_text.splitlines()
    for i in range(len(lines) - 1):
        title = lines[i].strip()
        underline = lines[i + 1].strip()
        if title and len(underline) >= len(title) and len(set(underline)) == 1 and underline[0] in "=-~^\"`#*+":
            return title
    return None


def collect_labels(entries: list[TocEntry]) -> dict[str, tuple[str, str]]:
    """
    Collect Sphinx `.. _label:` definitions across all chapters and their included files.
    Returns `{label: (typ_rel_path, anchor_id)}`.
    """
    labels: dict[str, tuple[str, str]] = {}
    for entry in entries:
        chap_slug = slugify(entry.docname)
        chap_typ = f"chapters/{chap_slug}.typ"
        files: list[tuple[Path, str]] = [(entry.path, chap_typ)]
        for inc in entry.includes:
            sec_slug = slugify(inc.stem)
            files.append((inc, f"chapters/{chap_slug}/{sec_slug}.typ"))

        for f, typ_rel in files:
            for line in f.read_text(encoding="utf-8").splitlines():
                m = _LABEL_RE.match(line.strip())
                if m:
                    lbl = m.group(1)
                    labels[lbl] = (typ_rel, slugify(lbl))
    return labels

"""Convert a Sphinx RST/inc project into a Shiroa Typst book directory."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from sphinx2shiroa.config import SphinxConfig, load_sphinx_config
from sphinx2shiroa.pandoc_rst import find_pandoc, rst_to_pandoc_json
from sphinx2shiroa.toctree import collect_labels, extract_first_heading, parse_toctree_entries, slugify
from sphinx2shiroa.typst_emit import TypstEmitter


def _typst_str(s: str) -> str:
    escaped = s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
    return f'"{escaped}"'


def _copy_templates(output_dir: Path) -> None:
    src_templates = Path(__file__).resolve().parents[2] / "templates"
    if src_templates.is_dir():
        shutil.copytree(src_templates, output_dir / "templates", dirs_exist_ok=True)


def _copy_figures(source_dir: Path, output_dir: Path) -> None:
    for folder_name in ("figures", "images", "_images"):
        src = source_dir / folder_name
        if src.is_dir():
            shutil.copytree(src, output_dir / folder_name, dirs_exist_ok=True)


def _typst_summary_label(title: str) -> str:
    """Escape leading `N. ` so Typst does not parse it as an ordered list inside `[...]`."""
    return re.sub(r"^(\d+)\.\s+", r"\1\\. ", title)


def _render_book_typ(
    config: SphinxConfig,
    summary_lines: list[str],
    repository: str | None = None,
) -> str:
    authors_tuple = ", ".join(_typst_str(a) for a in config.authors)
    if len(config.authors) == 1:
        authors_val = f"({authors_tuple},)"
    else:
        authors_val = f"({authors_tuple})"

    lines = [
        '#import "@preview/shiroa:0.4.0": *',
        "",
        "#show: book",
        "",
        "#book-meta(",
        f"  title: {_typst_str(config.title)},",
    ]
    if config.authors:
        lines.append(f"  authors: {authors_val},")
    if repository:
        lines.append(f"  repository: {_typst_str(repository)},")
    lines.append("  summary: [")
    lines.extend(f"    {line}" for line in summary_lines)
    lines.extend([
        "  ],",
        ")",
        "",
        "// re-export page template and helpers",
        '#import "/templates/page.typ": project',
        '#import "/templates/helpers.typ": lean-output, example-file, callout',
        "#let book-page = project",
        "#let cross-link = cross-link",
        "",
    ])
    return "\n".join(lines)


def _write_page(
    out_file: Path,
    title: str,
    body: str,
    is_chapter: bool = False,
) -> None:
    out_file.parent.mkdir(parents=True, exist_ok=True)
    header = (
        '#import "/book.typ": book-page, cross-link, lean-output, example-file, callout\n'
        f"#show: book-page.with(title: {_typst_str(title)}"
        + (", is-chapter: true" if is_chapter else "")
        + ")\n\n"
    )
    out_file.write_text(header + body.lstrip(), encoding="utf-8")


def _write_section_include(
    out_file: Path,
    sec_title: str,
    body: str,
) -> None:
    out_file.parent.mkdir(parents=True, exist_ok=True)
    header = (
        '#import "/book.typ": cross-link, lean-output, example-file, callout\n\n'
        f"= {sec_title}\n\n"
    )
    out_file.write_text(header + body.lstrip(), encoding="utf-8")


def convert_sphinx(
    source_dir: Path,
    output_dir: Path,
    repository: str | None = None,
) -> None:
    """Convert a Sphinx `source_dir` (containing `conf.py` and `index.rst`) to a Shiroa book."""
    source_dir = source_dir.resolve()
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    config = load_sphinx_config(source_dir)
    pandoc_bin = find_pandoc()

    index_rst = source_dir / "index.rst"
    if not index_rst.exists():
        raise FileNotFoundError(f"index.rst not found in {source_dir}")

    entries = parse_toctree_entries(index_rst, suffix=config.source_suffix)
    labels = collect_labels(entries)

    _copy_templates(output_dir)
    _copy_figures(source_dir, output_dir)

    summary_lines: list[str] = []

    # Generate preface/index page if index.rst has prose outside toctree
    raw_index = index_rst.read_text(encoding="utf-8")
    cleaned_index_lines: list[str] = []
    in_toc = False
    toc_indent = 0
    for line in raw_index.splitlines():
        s = line.strip()
        if not in_toc:
            if s == ".. toctree::":
                in_toc = True
                toc_indent = len(line) - len(line.lstrip())
                continue
            cleaned_index_lines.append(line)
        else:
            if s and (len(line) - len(line.lstrip())) <= toc_indent:
                in_toc = False
                if s == ".. toctree::":
                    in_toc = True
                    toc_indent = len(line) - len(line.lstrip())
                    continue
                cleaned_index_lines.append(line)

    index_doc = rst_to_pandoc_json("\n".join(cleaned_index_lines), pandoc_bin, strip_includes=True)
    index_body = TypstEmitter(labels, default_lang=config.highlight_language, strip_first_heading=True, source_dir=source_dir).emit_doc(index_doc)
    if index_body.strip():
        _write_page(output_dir / "chapters" / "00-preface.typ", "Preface", index_body, is_chapter=True)
        summary_lines.append('- #prefix-chapter("chapters/00-preface.typ")[Preface]')

    chap_num = 0
    for entry in entries:
        chap_slug = slugify(entry.docname)
        chap_raw = entry.path.read_text(encoding="utf-8")
        raw_chap_title = extract_first_heading(chap_raw) or entry.docname

        if entry.numbered:
            chap_num += 1
            chap_title = f"{chap_num}. {raw_chap_title}"
        else:
            chap_title = raw_chap_title

        chap_doc = rst_to_pandoc_json(chap_raw, pandoc_bin, strip_includes=True)
        chap_body = TypstEmitter(labels, default_lang=config.highlight_language, strip_first_heading=True, source_dir=source_dir).emit_doc(chap_doc)

        include_lines: list[str] = []
        for sec_idx, inc_path in enumerate(entry.includes, start=1):
            sec_slug = slugify(inc_path.stem)
            inc_raw = inc_path.read_text(encoding="utf-8")
            raw_sec_title = extract_first_heading(inc_raw) or inc_path.stem
            if entry.numbered:
                sec_title = f"{chap_num}.{sec_idx}. {raw_sec_title}"
            else:
                sec_title = raw_sec_title

            inc_doc = rst_to_pandoc_json(inc_raw, pandoc_bin, strip_includes=False)
            inc_body = TypstEmitter(labels, default_lang=config.highlight_language, strip_first_heading=True, source_dir=source_dir).emit_doc(inc_doc)
            sec_rel = f"{chap_slug}/{sec_slug}.typ"
            _write_section_include(output_dir / "chapters" / sec_rel, sec_title, inc_body)
            include_lines.append(f'#include "{sec_rel}"')

        full_chap_body = chap_body.rstrip()
        if include_lines:
            includes_block = "\n".join(include_lines) + "\n"
            full_chap_body = f"{full_chap_body}\n\n{includes_block}" if full_chap_body else includes_block

        chap_rel = f"chapters/{chap_slug}.typ"
        _write_page(output_dir / chap_rel, chap_title, full_chap_body, is_chapter=True)
        summary_lines.append(f'- #chapter("{chap_rel}")[{_typst_summary_label(chap_title)}]')

    book_typ = _render_book_typ(config, summary_lines, repository=repository)
    (output_dir / "book.typ").write_text(book_typ, encoding="utf-8")

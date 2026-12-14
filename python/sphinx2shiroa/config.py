"""Safely parse Sphinx `conf.py` metadata using Python's `ast` module."""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class SphinxConfig:
    title: str
    authors: list[str] = field(default_factory=list)
    copyright_notice: str | None = None
    highlight_language: str = "text"
    source_suffix: str = ".rst"


def _eval_literal_str(node: ast.AST) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def load_sphinx_config(source_dir: Path) -> SphinxConfig:
    """Load `conf.py` from `source_dir` without executing arbitrary Python code."""
    conf_path = source_dir / "conf.py"
    if not conf_path.exists():
        raise FileNotFoundError(f"conf.py not found in {source_dir}")

    tree = ast.parse(conf_path.read_text(encoding="utf-8"), filename=str(conf_path))
    values: dict[str, str] = {}
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
            val = _eval_literal_str(stmt.value)
            if val is not None:
                values[stmt.targets[0].id] = val

    title = values.get("project") or source_dir.parent.name
    raw_author = values.get("author", "")
    authors = [a.strip() for a in raw_author.split(",") if a.strip()] if raw_author else []
    copyright_notice = values.get("copyright")
    highlight_language = values.get("highlight_language", "text")
    source_suffix = values.get("source_suffix", ".rst")

    return SphinxConfig(
        title=title,
        authors=authors,
        copyright_notice=copyright_notice,
        highlight_language=highlight_language,
        source_suffix=source_suffix,
    )

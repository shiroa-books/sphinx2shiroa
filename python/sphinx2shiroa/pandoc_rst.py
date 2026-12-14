"""Run Pandoc to parse Sphinx RST/inc into Pandoc JSON AST."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

_INCLUDE_LINE_RE = re.compile(r"(?m)^\.\.\s+include::\s+.+$\n?")


def find_pandoc() -> str:
    """Locate Pandoc (system PATH or Quarto's bundled Pandoc)."""
    sys_pandoc = shutil.which("pandoc")
    if sys_pandoc:
        return sys_pandoc
    candidates = [
        Path.home() / ".local" / "opt" / "quarto" / "bin" / "tools" / "x86_64" / "pandoc",
        Path.home() / ".local" / "opt" / "quarto" / "bin" / "tools" / "pandoc",
        Path("/opt/quarto/bin/tools/x86_64/pandoc"),
    ]
    for c in candidates:
        if c.is_file():
            return str(c)
    raise FileNotFoundError("pandoc executable not found in PATH or Quarto installation.")


def preprocess_rst(rst_text: str, strip_includes: bool = True) -> str:
    """Clean Sphinx-specific directives before handing RST to Pandoc."""
    text = rst_text
    if strip_includes:
        text = _INCLUDE_LINE_RE.sub("", text)
    # Fix stray space in RST double-backtick inline literals like `` ` `*ᵥ`` ``
    text = re.sub(r"(?<!`)` `([^`\n]+)``", r"``\1``", text)
    return text


def rst_to_pandoc_json(rst_text: str, pandoc_bin: str, strip_includes: bool = True) -> dict:
    """Convert RST text to Pandoc JSON AST using `pandoc -f rst -t json`."""
    cleaned = preprocess_rst(rst_text, strip_includes=strip_includes)
    res = subprocess.run(
        [pandoc_bin, "-f", "rst", "-t", "json"],
        input=cleaned,
        text=True,
        capture_output=True,
        check=True,
    )
    return json.loads(res.stdout)

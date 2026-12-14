# sphinx2shiroa

Convert **Sphinx** (`conf.py` + `index.rst` + `.. toctree::` + `*.rst` / `*.inc`) projects into **Shiroa** Typst books (`book.typ` + `templates/` + per-section `.typ` files).

## Usage

```bash
PYTHONPATH=convertor/sphinx2shiroa/python python3 -m sphinx2shiroa.cli convert <sphinx-source-dir> -o <output-dir> [--repo <url>]
```

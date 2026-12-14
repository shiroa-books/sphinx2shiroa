"""CLI entrypoint for sphinx2shiroa."""

from __future__ import annotations

import argparse
from pathlib import Path

from sphinx2shiroa.converter import convert_sphinx


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="sphinx2shiroa",
        description="Convert a Sphinx RST/inc project into a Shiroa Typst book.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_conv = sub.add_parser("convert", help="Convert a Sphinx source directory")
    p_conv.add_argument("source_dir", type=Path, help="Path to Sphinx source directory (with conf.py and index.rst)")
    p_conv.add_argument("-o", "--output", type=Path, required=True, help="Output Shiroa book directory")
    p_conv.add_argument("--repo", type=str, default=None, help="Upstream repository URL for book-meta")

    args = parser.parse_args(argv)
    if args.command == "convert":
        convert_sphinx(args.source_dir, args.output, repository=args.repo)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

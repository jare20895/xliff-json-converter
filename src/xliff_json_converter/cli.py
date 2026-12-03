"""Command-line entry point."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .xliff import VERSIONS, XliffError, build, from_json, parse, report_markdown, to_json

EXIT_OK = 0
EXIT_MISSING = 1
EXIT_INVALID = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="xliff-json-converter",
        description="Convert XLIFF 1.2/2.0 to JSON locale files and back, preserving ids, notes, and states.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    to_j = sub.add_parser("to-json", help="XLIFF 1.2 or 2.0 to JSON")
    to_j.add_argument("input", type=Path)
    to_j.add_argument("--out", type=Path, help="output file (default: stdout)")
    to_j.add_argument("--nested", action="store_true", help="group dotted unit ids into nested objects")
    to_j.add_argument("--fail-on-missing", action="store_true", help="exit 1 when any unit has no target")

    to_x = sub.add_parser("to-xliff", help="JSON (flat or nested) to XLIFF")
    to_x.add_argument("input", type=Path)
    to_x.add_argument("--out", type=Path, help="output file (default: stdout)")
    to_x.add_argument(
        "--xliff-version",
        choices=VERSIONS,
        help="XLIFF version to write (default: the JSON `xliff_version`, else 1.2)",
    )

    rep = sub.add_parser("report", help="Markdown review report for an XLIFF file")
    rep.add_argument("input", type=Path)
    rep.add_argument("--out", type=Path, help="output file (default: stdout)")
    rep.add_argument("--fail-on-missing", action="store_true", help="exit 1 when any unit has no target")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "to-xliff":
            doc = from_json(json.loads(args.input.read_text(encoding="utf-8")))
            text = build(doc, args.xliff_version)
            missing = []
        else:
            doc = parse(args.input.read_text(encoding="utf-8"))
            if args.command == "to-json":
                data = to_json(doc, nested=args.nested)
                text = json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
            else:
                text = report_markdown(doc, title=f"XLIFF review: {args.input.name}")
            missing = [u.id for u in doc.units if not u.target]
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, XliffError) as exc:
        print(f"xliff-json-converter: {exc}", file=sys.stderr)
        return EXIT_INVALID

    if args.out:
        try:
            args.out.write_text(text, encoding="utf-8")
        except OSError as exc:
            print(f"xliff-json-converter: cannot write {args.out}: {exc.strerror or exc}", file=sys.stderr)
            return EXIT_INVALID
    else:
        sys.stdout.write(text)
    for uid in missing:
        print(f"xliff-json-converter: unit {uid} has no target", file=sys.stderr)
    if getattr(args, "fail_on_missing", False) and missing:
        return EXIT_MISSING
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())

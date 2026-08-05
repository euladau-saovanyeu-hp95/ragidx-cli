"""Command line entry point for the keyword note index."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import indexer


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ragidx", description="Keyword index over local notes."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    build_cmd = sub.add_parser("build", help="index a directory of notes")
    build_cmd.add_argument("root", type=Path)
    build_cmd.add_argument("--db", type=Path, default=Path("idx.db"))

    query_cmd = sub.add_parser("query", help="look up the top-k notes for a query")
    query_cmd.add_argument("terms", nargs="+")
    query_cmd.add_argument("--db", type=Path, default=Path("idx.db"))
    query_cmd.add_argument("-k", type=int, default=5)
    query_cmd.add_argument("--json", action="store_true")
    return parser


def run_build(args) -> int:
    try:
        stats = indexer.build(args.root, args.db)
    except NotADirectoryError:
        print(f"ragidx: not a directory: {args.root}", file=sys.stderr)
        return 2
    print(f"indexed {stats['notes']} notes into {stats['db']}")
    return 0


def run_query(args) -> int:
    if not args.db.is_file():
        print(f"ragidx: missing index: {args.db}", file=sys.stderr)
        return 2
    conn = indexer.connect(args.db)
    try:
        results = indexer.search(conn, " ".join(args.terms), args.k)
    finally:
        conn.close()
    if args.json:
        print(json.dumps(results, indent=2))
    elif not results:
        print("no matches")
    else:
        for rank, hit in enumerate(results, start=1):
            print(f"{rank}. {hit['path']} ({hit['score']})")
            print(f"   {hit['preview']}")
    return 0


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "build":
        return run_build(args)
    return run_query(args)


if __name__ == "__main__":
    raise SystemExit(main())

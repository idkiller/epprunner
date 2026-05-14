from __future__ import annotations

import argparse
import json
from pathlib import Path

from .config import ConfigLoader
from .db import SQLiteRepository
from .executor import JobExecutor


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="energycase")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="Generate and run EnergyPlus cases")
    run.add_argument("--config", required=True)
    run.add_argument("--force", action="store_true")

    list_cmd = sub.add_parser("list", help="List cases")
    list_cmd.add_argument("--db", required=True)

    search = sub.add_parser("search", help="Search cases")
    search.add_argument("--db", required=True)
    search.add_argument("--keyword")
    search.add_argument("--case-type")
    search.add_argument("--changed-option")
    search.add_argument("--metric")

    show = sub.add_parser("show", help="Show one case")
    show.add_argument("--db", required=True)
    show.add_argument("--case-id", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "run":
        config = ConfigLoader().load(args.config)
        JobExecutor(config, SQLiteRepository(config["sqlite_db"])).run(force=args.force)
        return 0
    repo = SQLiteRepository(Path(args.db))
    if args.command == "list":
        for row in repo.list_cases():
            print(f"{row['case_id']}\t{row['case_type']}\t{row['status']}\t{row['name']}")
        return 0
    if args.command == "search":
        rows = repo.search(args.keyword, args.case_type, args.changed_option, args.metric)
        for row in rows:
            print(f"{row['case_id']}\t{row['case_type']}\t{row['status']}\t{row['name']}")
        return 0
    if args.command == "show":
        result = repo.show_case(args.case_id)
        if not result:
            print(f"Case not found: {args.case_id}")
            return 1
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

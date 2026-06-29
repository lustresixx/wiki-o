from __future__ import annotations

import argparse
import json
from pathlib import Path

from wiki_o import __version__
from wiki_o.config import load_settings
from wiki_o.pipeline import build_navigation_wiki


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="wiki-o", description="Developer Navigation Wiki Builder")
    subparsers = parser.add_subparsers(dest="command", required=True)

    build = subparsers.add_parser("build", help="Build agent-friendly wiki indexes from Markdown sources")
    build.add_argument("--source", required=True, type=Path, help="Source Markdown wiki directory")
    build.add_argument("--output", required=True, type=Path, help="Output directory")
    build.add_argument("--env-file", type=Path, default=None, help="Optional .env file with model/settings")
    build.add_argument("--profile-mode", choices=["auto", "heuristic", "llm", "hybrid"], default=None, help="Profiling mode")

    subparsers.add_parser("version", help="Print version")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "version":
        print(f"wiki-o {__version__}")
        return 0
    if args.command == "build":
        settings = load_settings(args.env_file)
        build_navigation_wiki(args.source, args.output, settings=settings, profile_mode=args.profile_mode)
        print(f"Generated navigation wiki at {args.output}")
        metadata = _read_run_metadata(args.output)
        if metadata:
            print(
                "Profiler: {profiler}, LLM calls: {calls}, failures: {failures}".format(
                    profiler=metadata.get("profiler", "unknown"),
                    calls=metadata.get("llm_calls", 0),
                    failures=metadata.get("llm_failures", 0),
                )
            )
        return 0
    parser.error(f"unknown command: {args.command}")
    return 2


def _read_run_metadata(output: Path) -> dict[str, object]:
    path = output / "agent-index" / "run-metadata.json"
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


if __name__ == "__main__":
    raise SystemExit(main())
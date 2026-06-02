from __future__ import annotations

import argparse
import sys
from pathlib import Path

from awesome_stars.ai_classifier import classify_repositories
from awesome_stars.config import AwesomeStarsError, Settings
from awesome_stars.github_client import fetch_starred
from awesome_stars.markdown import generate_readme
from awesome_stars.storage import load_classified, load_stars, save_stars


def _resolve_stars_path(settings: Settings, stars_file: Path | None) -> Path:
    return stars_file or settings.stars_path


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="awesome-stars")
    subparsers = parser.add_subparsers(dest="command", required=True)

    fetch_parser = subparsers.add_parser("fetch", help="Fetch starred repos from GitHub")
    fetch_parser.add_argument("--limit", type=int, default=None)
    fetch_parser.add_argument("--stars-file", type=Path, default=None)

    classify_parser = subparsers.add_parser("classify", help="Classify repos using AI")
    classify_parser.add_argument("--force", action="store_true")
    classify_parser.add_argument("--limit", type=int, default=None)
    classify_parser.add_argument("--batch-size", type=int, default=None)
    classify_parser.add_argument("--stars-file", type=Path, default=None)
    classify_parser.add_argument("--classified-file", type=Path, default=None)

    generate_parser = subparsers.add_parser("generate", help="Generate README from stored data")
    generate_parser.add_argument("--output", type=Path, default=None)
    generate_parser.add_argument("--stars-file", type=Path, default=None)
    generate_parser.add_argument("--classified-file", type=Path, default=None)

    run_parser = subparsers.add_parser("run", help="Run fetch -> classify -> generate")
    run_parser.add_argument("--force", action="store_true")
    run_parser.add_argument("--limit", type=int, default=None)
    run_parser.add_argument("--batch-size", type=int, default=None)
    run_parser.add_argument("--output", type=Path, default=None)
    run_parser.add_argument("--stars-file", type=Path, default=None)
    run_parser.add_argument("--classified-file", type=Path, default=None)

    return parser


def _run_fetch(settings: Settings, limit: int | None, stars_file: Path | None = None) -> Path:
    stars = fetch_starred(settings, limit=limit)
    target = _resolve_stars_path(settings, stars_file)
    save_stars(target, stars)
    print(f"Fetched {len(stars.repositories)} repositories into {target}")
    return target


def _run_classify(
    settings: Settings,
    force: bool,
    limit: int | None,
    batch_size: int | None,
    stars_file: Path | None = None,
    classified_file: Path | None = None,
) -> Path:
    stars_input = _resolve_stars_path(settings, stars_file)
    classified_target = classified_file or settings.classified_path
    summary = classify_repositories(
        settings,
        force=force,
        limit=limit,
        batch_size=batch_size,
        stars_path=stars_input,
        classified_input_path=classified_target,
        classified_output_path=classified_target,
    )
    print(
        "Classification completed. "
        f"Total={summary.total} cached={summary.cached} newly_classified={summary.classified_now} "
        f"final={summary.final_count}"
    )
    print(f"Classified output written to {classified_target}")
    return classified_target


def _run_generate(
    settings: Settings,
    output: Path | None,
    stars_file: Path | None = None,
    classified_file: Path | None = None,
) -> None:
    stars_path = _resolve_stars_path(settings, stars_file)
    classified_path = classified_file or settings.classified_path
    stars = load_stars(stars_path)
    store = load_classified(classified_path)
    target = output or settings.output_path
    generate_readme(stars, store, target)
    print(f"Generated README at {target}")


def main(argv: list[str] | None = None) -> int:
    try:
        from dotenv import load_dotenv as dotenv_loader

        dotenv_loader()
    except ImportError:  # pragma: no cover
        pass

    parser = _build_parser()
    args = parser.parse_args(argv)
    settings = Settings.from_env(Path.cwd())

    try:
        if args.command == "fetch":
            _run_fetch(settings, args.limit, args.stars_file)
        elif args.command == "classify":
            _run_classify(
                settings,
                args.force,
                args.limit,
                args.batch_size,
                args.stars_file,
                args.classified_file,
            )
        elif args.command == "generate":
            _run_generate(settings, args.output, args.stars_file, args.classified_file)
        elif args.command == "run":
            stars_output = _run_fetch(settings, args.limit, args.stars_file)
            classified_output = _run_classify(
                settings,
                args.force,
                args.limit,
                args.batch_size,
                stars_output,
                args.classified_file,
            )
            _run_generate(settings, args.output, stars_output, classified_output)
        else:  # pragma: no cover
            parser.error("Unknown command")
    except AwesomeStarsError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

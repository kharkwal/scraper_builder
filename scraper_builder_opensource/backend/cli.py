"""Command-line interface for the Web Scraper Builder."""

from __future__ import annotations

import argparse
import asyncio
import sys

import structlog

from backend.config.settings import Settings
from backend.agents.manager import AgentManager

logger = structlog.get_logger(__name__)


# -----------------------------------------------------------------------------
# Sub-command handlers
# -----------------------------------------------------------------------------


def _run_generate(args: argparse.Namespace) -> None:
    """Run the full generation pipeline."""
    settings = Settings()
    manager = AgentManager(settings=settings)
    asyncio.run(
        manager.run_pipeline(
            url=args.url,
            project_name=args.project,
            skip_testing=args.skip_testing,
        )
    )


def _run_analyze(args: argparse.Namespace) -> None:
    """Run only the analysis stage."""
    settings = Settings()
    manager = AgentManager(settings=settings)
    asyncio.run(
        manager.run_pipeline(
            project_name=args.project,
            domain=args.domain,
            stages=["analyze"],
        )
    )


def _run_script(args: argparse.Namespace) -> None:
    """Run only the script-generation stage."""
    settings = Settings()
    manager = AgentManager(settings=settings)
    asyncio.run(
        manager.run_pipeline(
            project_name=args.project,
            domain=args.domain,
            stages=["script"],
        )
    )


def _run_test(args: argparse.Namespace) -> None:
    """Run only the test-and-fix stage."""
    settings = Settings()
    manager = AgentManager(settings=settings)
    asyncio.run(
        manager.run_pipeline(
            project_name=args.project,
            domain=args.domain,
            stages=["test"],
        )
    )


# -----------------------------------------------------------------------------
# CLI definition
# -----------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser with sub-commands."""
    parser = argparse.ArgumentParser(
        prog="wsb",
        description="Web Scraper Builder -- generate Python scrapers from recorded browser interactions.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # generate ----------------------------------------------------------------
    gen_parser = subparsers.add_parser(
        name="generate",
        help="Run the full generation pipeline (analyze + script + test).",
    )
    gen_parser.add_argument("--url", required=True, help="Target URL to scrape.")
    gen_parser.add_argument("--project", required=True, help="Project name.")
    gen_parser.add_argument(
        "--skip-testing",
        action="store_true",
        default=False,
        help="Skip the automated testing phase.",
    )
    gen_parser.set_defaults(func=_run_generate)

    # analyze -----------------------------------------------------------------
    analyze_parser = subparsers.add_parser(
        name="analyze",
        help="Run the analysis stage only.",
    )
    analyze_parser.add_argument("--project", required=True, help="Project name.")
    analyze_parser.add_argument("--domain", required=True, help="Domain to analyze.")
    analyze_parser.set_defaults(func=_run_analyze)

    # script ------------------------------------------------------------------
    script_parser = subparsers.add_parser(
        name="script",
        help="Run the script-generation stage only.",
    )
    script_parser.add_argument("--project", required=True, help="Project name.")
    script_parser.add_argument("--domain", required=True, help="Domain to generate script for.")
    script_parser.set_defaults(func=_run_script)

    # test --------------------------------------------------------------------
    test_parser = subparsers.add_parser(
        name="test",
        help="Run the test-and-fix stage only.",
    )
    test_parser.add_argument("--project", required=True, help="Project name.")
    test_parser.add_argument("--domain", required=True, help="Domain to test.")
    test_parser.set_defaults(func=_run_test)

    return parser


def main() -> None:
    """Entry point for the CLI."""
    parser = build_parser()
    args = parser.parse_args()

    try:
        args.func(args)
    except KeyboardInterrupt:
        logger.info("interrupted")
        sys.exit(130)
    except Exception:
        logger.exception("cli_error")
        sys.exit(1)


if __name__ == "__main__":
    main()
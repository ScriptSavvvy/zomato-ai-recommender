"""Application entry point for the Zomato recommender CLI."""

from __future__ import annotations

from collections.abc import Sequence

from zomato_recommender.presentation.cli import main as cli_main


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command-line interface."""

    return cli_main(argv)


if __name__ == "__main__":
    raise SystemExit(main())

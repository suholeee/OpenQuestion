#!/usr/bin/env python3
"""Print one blinded response with the pre-registered scoring context."""
import argparse
import sys

from scoring_context import rendered_view


def main() -> None:
    parser = argparse.ArgumentParser(description="View one blinded response for scoring.")
    parser.add_argument("question_id", help="Question ID, e.g. N001")
    parser.add_argument("model_letter", help="Blinded model letter: A, B, or C")
    parser.add_argument(
        "--source",
        choices=["destyled", "original", "stripped"],
        default="destyled",
        help="Which blinded response directory to read from",
    )
    args = parser.parse_args()

    sys.stdout.write(rendered_view(args.question_id, args.model_letter, source=args.source))
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()

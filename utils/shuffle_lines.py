import argparse
import random
import sys
from pathlib import Path
from typing import List, TextIO


def shuffle_lines(source: TextIO, destination: TextIO) -> None:
    """Write all input lines to the destination in random order."""
    lines: List[str] = list(source)
    random.shuffle(lines)
    destination.writelines(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Randomly shuffle the lines in a text file."
    )
    parser.add_argument("input", type=Path, help="Input text file")
    parser.add_argument(
        "-o",
        "--output",
        default="-",
        help="Output path, or '-' for stdout (default: stdout)",
    )
    args = parser.parse_args()

    try:
        with args.input.open("r", encoding="utf-8", newline="") as source:
            if args.output == "-":
                shuffle_lines(source, sys.stdout)
            else:
                with Path(args.output).open(
                    "w", encoding="utf-8", newline=""
                ) as destination:
                    shuffle_lines(source, destination)
    except OSError as error:
        parser.error(str(error))

    if args.output != "-":
        print(f"Shuffled lines from {args.input}; wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

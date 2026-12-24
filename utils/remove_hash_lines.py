import argparse
import sys
from pathlib import Path
from typing import TextIO


def remove_hash_lines(source: TextIO, destination: TextIO) -> int:
    """Copy lines that do not begin with '#' and return the number removed."""
    removed = 0
    for line in source:
        if line.startswith("#"):
            removed += 1
        else:
            destination.write(line)
    return removed


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Remove lines beginning with '#' from a text file."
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
                removed = remove_hash_lines(source, sys.stdout)
            else:
                with Path(args.output).open(
                    "w", encoding="utf-8", newline=""
                ) as destination:
                    removed = remove_hash_lines(source, destination)
    except OSError as error:
        parser.error(str(error))

    if args.output != "-":
        print(f"Removed {removed} lines from {args.input}; wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

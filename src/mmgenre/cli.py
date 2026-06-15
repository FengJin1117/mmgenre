"""Command-line statistics for MMGenre."""

from __future__ import annotations

import argparse
from collections import Counter

from .data import load_scores


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarize MMGenre symbolic scores")
    parser.add_argument("--genre", action="append", dest="genres")
    parser.add_argument("--phoneme-set", choices=("opencpop", "gtsinger"), default="opencpop")
    parser.add_argument("--data-dir")
    args = parser.parse_args()

    scores = load_scores(
        genres=args.genres, phoneme_set=args.phoneme_set, data_dir=args.data_dir
    )
    counts = Counter((score.genre, score.subgenre) for score in scores)
    print(f"Total segments: {len(scores)}")
    for (genre, subgenre), count in sorted(counts.items()):
        print(f"{genre:12} {subgenre:28} {count:4}")


if __name__ == "__main__":
    main()


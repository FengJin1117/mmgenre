"""Load and validate MMGenre symbolic scores."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional, Sequence, Tuple

PHONEME_SETS = ("opencpop", "gtsinger")
TECHNIQUE_FIELDS = (
    "bubble_tech",
    "breathe_tech",
    "pharyngeal_tech",
    "vibrato_tech",
    "glissando_tech",
    "mixed_tech",
    "falsetto_tech",
    "weak_tech",
    "strong_tech",
)


@dataclass(frozen=True)
class ScoreRecord:
    """One aligned singing-score segment."""

    id: str
    genre: str
    subgenre: str
    lyrics: str
    phonemes: Tuple[str, ...]
    midi_notes: Tuple[int, ...]
    syllable_durations: Tuple[float, ...]
    phoneme_durations: Tuple[float, ...]
    slur_flags: Tuple[int, ...]
    techniques: Optional[Mapping[str, Tuple[int, ...]]] = None


def _resolve_data_dir(data_dir: Optional[Path | str]) -> Path:
    if data_dir is not None:
        root = Path(data_dir).expanduser().resolve()
    else:
        root = Path(__file__).resolve().parents[2] / "data"
    if not (root / "genre_taxonomy.json").is_file():
        raise FileNotFoundError(
            f"MMGenre data directory not found at {root}. "
            "Pass data_dir=... when using the package outside the repository."
        )
    return root


def load_taxonomy(data_dir: Optional[Path | str] = None) -> dict[str, Any]:
    """Load the genre hierarchy and official segment counts."""

    root = _resolve_data_dir(data_dir)
    with (root / "genre_taxonomy.json").open(encoding="utf-8") as handle:
        return json.load(handle)


def _normalize_genres(
    genres: Optional[str | Sequence[str]], available: Iterable[str]
) -> list[str]:
    choices = list(available)
    if genres is None or genres == "all":
        return choices
    requested = [genres] if isinstance(genres, str) else list(genres)
    unknown = sorted(set(requested) - set(choices))
    if unknown:
        raise ValueError(
            f"Unknown genre(s): {', '.join(unknown)}. "
            f"Available genres: {', '.join(choices)}"
        )
    return [genre for genre in choices if genre in requested]


def _parse_identity(item_id: str, expected_genre: str) -> tuple[str, str]:
    prefix = f"{expected_genre}_"
    marker = "_suno_"
    if not item_id.startswith(prefix) or marker not in item_id:
        raise ValueError(f"Invalid MMGenre item ID: {item_id}")
    return expected_genre, item_id[len(prefix) :].split(marker, 1)[0]


def _load_techniques(path: Path) -> dict[str, Mapping[str, Tuple[int, ...]]]:
    with path.open(encoding="utf-8") as handle:
        rows = json.load(handle)
    result = {}
    for row in rows:
        phoneme_count = len(row["ph_list"])
        techniques = {}
        for field in TECHNIQUE_FIELDS:
            values = tuple(int(value) for value in row[field])
            if len(values) != phoneme_count:
                raise ValueError(
                    f"{row['item_name']}: {field} has {len(values)} values, "
                    f"expected {phoneme_count}"
                )
            techniques[field] = values
        result[row["item_name"]] = techniques
    return result


def _parse_txt_row(line: str, path: Path, line_number: int) -> tuple[Any, ...]:
    fields = line.rstrip("\n").split("|")
    if len(fields) != 7:
        raise ValueError(f"{path}:{line_number}: expected 7 fields, got {len(fields)}")
    item_id, lyrics, phonemes, notes, syb_durs, ph_durs, slurs = fields
    parsed = (
        tuple(phonemes.split()),
        tuple(int(value) for value in notes.split()),
        tuple(float(value) for value in syb_durs.split()),
        tuple(float(value) for value in ph_durs.split()),
        tuple(int(value) for value in slurs.split()),
    )
    lengths = {len(values) for values in parsed}
    if len(lengths) != 1:
        raise ValueError(
            f"{path}:{line_number}: aligned fields have different lengths "
            f"{[len(values) for values in parsed]}"
        )
    return item_id, lyrics, *parsed


def load_scores(
    genres: Optional[str | Sequence[str]] = None,
    phoneme_set: str = "opencpop",
    include_tech: bool = False,
    data_dir: Optional[Path | str] = None,
) -> list[ScoreRecord]:
    """Load validated MMGenre score records.

    Args:
        genres: One genre, a sequence of genres, or ``None``/``"all"``.
        phoneme_set: ``"opencpop"`` or ``"gtsinger"``.
        include_tech: Include GTSinger phoneme-level technique labels.
        data_dir: Optional path to the repository's ``data`` directory.
    """

    if phoneme_set not in PHONEME_SETS:
        raise ValueError(
            f"Unsupported phoneme_set {phoneme_set!r}; choose from {PHONEME_SETS}"
        )
    if include_tech and phoneme_set != "gtsinger":
        raise ValueError("include_tech=True requires phoneme_set='gtsinger'")

    root = _resolve_data_dir(data_dir)
    taxonomy = load_taxonomy(root)
    selected = _normalize_genres(genres, taxonomy["genres"])
    if include_tech and "rock" in selected:
        raise ValueError(
            "Technique labels are unavailable for rock because the official "
            "rock/gtsinger.json file is not included in the dataset release"
        )

    records = []
    for genre in selected:
        txt_path = root / genre / f"{phoneme_set}.txt"
        techniques = (
            _load_techniques(root / genre / "gtsinger.json") if include_tech else {}
        )
        with txt_path.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                if not line.strip():
                    continue
                item_id, lyrics, phonemes, notes, syb_durs, ph_durs, slurs = (
                    _parse_txt_row(line, txt_path, line_number)
                )
                item_genre, subgenre = _parse_identity(item_id, genre)
                item_techniques = techniques.get(item_id) if include_tech else None
                if include_tech and item_techniques is None:
                    raise ValueError(f"No technique labels found for {item_id}")
                records.append(
                    ScoreRecord(
                        id=item_id,
                        genre=item_genre,
                        subgenre=subgenre,
                        lyrics=lyrics,
                        phonemes=phonemes,
                        midi_notes=notes,
                        syllable_durations=syb_durs,
                        phoneme_durations=ph_durs,
                        slur_flags=slurs,
                        techniques=item_techniques,
                    )
                )
    return records


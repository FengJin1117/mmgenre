import json
import tempfile
import unittest
from pathlib import Path

from mmgenre import load_scores, load_taxonomy


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


class LoadScoresTest(unittest.TestCase):
    def test_taxonomy_totals(self):
        taxonomy = load_taxonomy(DATA)
        self.assertEqual(taxonomy["total_count"], 3152)
        self.assertEqual(taxonomy["genre_count"], 10)
        self.assertEqual(taxonomy["subgenre_count"], 26)
        self.assertEqual(
            sum(item["count"] for item in taxonomy["genres"].values()), 3152
        )
        scores = load_scores(data_dir=DATA)
        actual = {}
        for score in scores:
            actual.setdefault(score.genre, {})
            actual[score.genre][score.subgenre] = (
                actual[score.genre].get(score.subgenre, 0) + 1
            )
        expected = {
            genre: details["subgenres"]
            for genre, details in taxonomy["genres"].items()
        }
        self.assertEqual(actual, expected)

    def test_all_txt_scores_are_valid(self):
        for phoneme_set in ("opencpop", "gtsinger"):
            scores = load_scores(phoneme_set=phoneme_set, data_dir=DATA)
            self.assertEqual(len(scores), 3152)
            for score in scores:
                lengths = {
                    len(score.phonemes),
                    len(score.midi_notes),
                    len(score.syllable_durations),
                    len(score.phoneme_durations),
                    len(score.slur_flags),
                }
                self.assertEqual(len(lengths), 1, score.id)

    def test_genre_selection_and_identity(self):
        scores = load_scores(["jazz", "pop"], data_dir=DATA)
        self.assertEqual(len(scores), 830)
        self.assertEqual({score.genre for score in scores}, {"jazz", "pop"})
        self.assertIn(scores[0].subgenre, load_taxonomy(DATA)["genres"]["jazz"]["subgenres"])

    def test_gtsinger_techniques(self):
        scores = load_scores(
            "blues", phoneme_set="gtsinger", include_tech=True, data_dir=DATA
        )
        self.assertEqual(len(scores), 247)
        for score in scores:
            self.assertEqual(len(score.techniques), 9)
            self.assertTrue(
                all(len(values) == len(score.phonemes) for values in score.techniques.values())
            )

    def test_invalid_options(self):
        with self.assertRaisesRegex(ValueError, "Unsupported phoneme_set"):
            load_scores(phoneme_set="unknown", data_dir=DATA)
        with self.assertRaisesRegex(ValueError, "Unknown genre"):
            load_scores("metal", data_dir=DATA)
        with self.assertRaisesRegex(ValueError, "requires phoneme_set='gtsinger'"):
            load_scores("pop", include_tech=True, data_dir=DATA)
        with self.assertRaisesRegex(ValueError, "unavailable for rock"):
            load_scores("rock", phoneme_set="gtsinger", include_tech=True, data_dir=DATA)

    def test_malformed_txt_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "genre_taxonomy.json").write_text(
                json.dumps(
                    {
                        "total_count": 1,
                        "genre_count": 1,
                        "subgenre_count": 1,
                        "genres": {"pop": {"count": 1, "subgenres": {"synthpop": 1}}},
                    }
                ),
                encoding="utf-8",
            )
            (root / "pop").mkdir()
            (root / "pop" / "opencpop.txt").write_text(
                "pop_synthpop_suno_000_00|text|a b|60|1 1|1 1|0 0\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "different lengths"):
                load_scores("pop", data_dir=root)


if __name__ == "__main__":
    unittest.main()

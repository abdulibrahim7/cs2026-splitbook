import sqlite3
import tempfile
import unittest
from pathlib import Path

from pydantic import ValidationError

from docs.before import prototype
from domain import Conflict, Entry, Open, Reviewed, compare
from formats import TimingCSV
from service import Debriefs, SaveComparison

SAMPLE = dict(track="Buttonwillow 13CW", reference=[24, 50, 35], driver=[24.6, 50.9, 34.8])


class ComparisonTests(unittest.TestCase):
    def test_demo_seconds_and_exact_delta(self):
        result = compare(Entry(**SAMPLE))
        self.assertEqual([r["delta_ms"] for r in result["sectors"]], [600, 900, -200])
        self.assertEqual((result["total_ms"], result["focus"]), (1300, 2))

    def test_percentage_reorders_the_same_loss(self):
        result = compare(Entry(**SAMPLE, mode="percent"))
        self.assertEqual(result["focus"], 1)
        self.assertEqual(result["sectors"][0]["percent"], 2.5)
        self.assertEqual(result["total_ms"], 1300)

    def test_no_losses(self):
        self.assertIsNone(compare(Entry(track="A", reference=[2]*3, driver=[1, 2, 2]))["focus"])

    def test_first_tied_loss_wins(self):
        r = compare(Entry(track="A", reference=[1.001]*3, driver=[1.002, 1.002, 1]))
        self.assertEqual((r["focus"], r["total_ms"]), (1, 1))

    def test_rounding_never_picks_a_false_tie(self):
        r = compare(Entry(track="A", reference=[1001, 1000, 1],
                          driver=[1001.001, 1000.001, 1], mode="percent"))
        self.assertEqual(r["focus"], 2)

    def test_reject_bad_times(self):
        for value in (0, -1, "3.9995", "NaN", "Infinity", 4000):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                Entry(track="A", reference=[value, 20, 30], driver=[1]*3)

    def test_initial_slice_regression(self):
        for mode in ("seconds", "percent"):
            db = sqlite3.connect(":memory:")
            try:
                old = prototype.save(db, **SAMPLE, mode=mode)
                new = compare(Entry(**SAMPLE, mode=mode))
                self.assertEqual(old["focus"], new["focus"])
                self.assertEqual(old["total"] * 1000, new["total_ms"])
            finally:
                db.close()

    def test_state_changes(self):
        self.assertIsInstance(Open().apply("review").apply("reopen"), Open)
        with self.assertRaises(Conflict):
            Reviewed().apply("review")

    def test_csv_column_order_is_checked(self):
        with self.assertRaises(ValueError):
            TimingCSV.parse("A", "percent", "sector,driver,reference\n1,2,3\n2,3,4\n3,4,5")

    def test_observer_failure_rolls_back_both_writes(self):
        def fail(*args):
            raise RuntimeError("event log unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            book = Debriefs(Path(tmp) / "test.sqlite")
            book.subscribe(fail)
            with self.assertRaises(RuntimeError):
                book.run(SaveComparison(Entry(**SAMPLE)))
            self.assertEqual(book.recent(), [])

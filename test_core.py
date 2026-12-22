import unittest, tempfile
from types import SimpleNamespace
from openpyxl import load_workbook
from core import *


class Test(unittest.TestCase):
    def test_filter(self):
        for p in ["ABC1234", "abc-1d23"]:
            self.assertTrue(read_plate(SimpleNamespace(text=p, confidence=[0.9] * 7)))
            self.assertFalse(read_plate(SimpleNamespace(text=p, confidence=0.89)))
        self.assertFalse(read_plate(SimpleNamespace(text="ABC123", confidence=0.99)))

    def test_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            h = History(":memory:")
            self.addCleanup(h.db.close)
            for days in (0, 95, 101):
                h.add(datetime.now() - timedelta(days=days), "Pista", "ABC1234", 0.965)
            h.prune()
            h.export(tmp + "/a.xlsx")
            rows = list(load_workbook(tmp + "/a.xlsx").active.values)
            self.assertEqual(len(rows), 3)
            self.assertEqual(rows[1][2:5], ("Pista", "ABC1234", 96.5))

    def test_vehicle(self):
        self.assertEqual(
            details({"basico": {"modelo": "A"}, "fipe": [{"valor": 123}]})[5], "123"
        )
        self.assertFalse(details({"fipe": [{}, {}]})[5])

    def test_visits(self):
        v = Visits()
        t = datetime.now()
        for seconds, cam, expected in [
            (0, 1, False),
            (0, 1, False),
            (1, 1, True),
            (5, 2, False),
            (306, 1, False),
            (307, 1, True),
        ]:
            self.assertEqual(
                v.accept(cam, t + timedelta(seconds=seconds), "ABC1D23"), expected
            )

    def test_period(self):
        h = History(":memory:")
        self.addCleanup(h.db.close)
        for day in (1, 2, 2):
            i = h.add(datetime(2026, 11, day), "Entrada", "ABC1D23", 0.94)
        h.owner("ABC1D23", "João")
        h.refuel(i, True)
        self.assertEqual(h.counts("JOÃO", "2026-11"), (3, 1))
        self.assertEqual(h.counts("ABC-1D23", "2026-11-02"), (2, 1))
        h.refuel(i, False)
        self.assertEqual(h.counts(), (3, 0))

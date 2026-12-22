import unittest, tempfile
from types import SimpleNamespace
from openpyxl import load_workbook
from core import *


class Test(unittest.TestCase):
    def test_filter(self):
        for p in ["ABC1234", "abc-1d23"]:
            self.assertTrue(
                read_plate(SimpleNamespace(text=p, confidence=[0.9] * 7), 90)
            )
            self.assertFalse(read_plate(SimpleNamespace(text=p, confidence=0.89), 90))
        self.assertFalse(
            read_plate(SimpleNamespace(text="ABC123", confidence=0.99), 90)
        )

    def test_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            h = History(":memory:")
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

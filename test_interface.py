import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import unittest, tempfile
from unittest.mock import patch
import app
from PySide6.QtTest import QTest
from PySide6.QtCore import QPoint, Qt
import numpy as np


class Interface(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = app.QApplication.instance() or app.QApplication([])
        app.configure(cls.qt)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = app.Path(tmp.name)
        self.enterContext(
            patch.multiple(
                app, ROOT=root, DB=root / "test.db", start=lambda *args: None
            )
        )
        self.ui = app.App(False)
        self.addCleanup(self.ui.close)

    def test_filter(self):
        ui = self.ui
        for i in range(101):
            ui.h.add(app.datetime.now(), "Pista", "ABC1234", 0.99)
        ui.h.owner("ABC1234", "Ana")
        ui.search.setText("ana")
        self.assertEqual(ui.total.text(), "101")
        ui.next.click()
        self.assertEqual(ui.list.count(), 1)
        ui.search.setText("ABC-1234")
        self.assertEqual(ui.list.count(), 100)
        ui.search.setText("ZZZ")
        self.assertFalse(ui.fipe.isEnabled())

    def test_camera(self):
        ui = self.ui
        ui.store_camera("1", "Pista", True)
        c = ui.cams["1"]
        c.frame = (app.datetime.now(), np.zeros((360, 640, 3), dtype=np.uint8))
        d = app.AreaDialog(ui, c, c.frame[1])
        d.show()
        self.qt.processEvents()
        p = d.view.target().topLeft()
        QTest.mousePress(d.view, Qt.LeftButton, pos=p + QPoint(10, 10))
        QTest.mouseRelease(d.view, Qt.LeftButton, pos=p + QPoint(180, 100))
        self.assertTrue(d.view.area)
        ui.set_area(c, d.view.area)
        d.close()
        ui.store_camera("1", "Saída", False)
        self.assertTrue(ui.cams["1"].area)
        ui.store_camera("1", "Entrada", True)
        self.assertIsNone(ui.cams["1"].area)
        ui.remove_camera(ui.cams["1"])
        self.assertFalse(ui.tiles)

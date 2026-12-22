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

    def test_settings(self):
        ui = self.ui
        ui.settings.click()
        self.assertTrue(ui.options.isVisible())
        ui.options.hide()
        ui.search.setText("ABC1234")
        with patch.object(
            app.QFileDialog, "getSaveFileName", return_value=("test.xlsx", "")
        ), patch.object(app.History, "export") as export, patch.object(
            app, "start", side_effect=lambda fn: fn()
        ):
            ui.excel.trigger()
            export.assert_called_once_with("test.xlsx", "ABC1234", ui.period)
        ui.up.trigger()
        self.assertFalse(ui.up.isEnabled())
        ui.offer({"version": "v1.0.0"}, True)
        self.assertIn("v1.0.0", ui.up.text())
        self.assertTrue(ui.up.isEnabled())

    def test_light_theme_and_vehicle_menu(self):
        ui = self.ui
        ui.light.setChecked(True)
        ui.h.add(app.datetime.now(), "Entrada", "ABC1234", 0.99)
        ui.refresh()
        for action in (ui.owner_btn, ui.fipe):
            self.assertIn(action, ui.options.actions())
            self.assertIn("ABC1234", action.text())
        other = app.App(False)
        self.addCleanup(other.close)
        self.assertTrue(other.light.isChecked())
        self.assertEqual(other.board.layout().spacing(), 0)
        other.light.setChecked(False)

    def test_alerts(self):
        ui = self.ui
        d = app.alerts.AlertsDialog(ui)
        d.watch.setPlainText("abc-1234\nABC1234\nABC1D23")
        d.channel.setText("-100123456789")
        token = "123:" + "x" * 32
        d.token.setText(token)
        d.enabled.setChecked(True)
        with patch.object(app.keyring, "set_password") as save:
            d.save()
            save.assert_called_once_with(*app.alerts.KEY, token)
        self.assertNotIn(token, app.Path(ui.prefs.fileName()).read_text())
        self.assertEqual(ui.watch, {"ABC1234", "ABC1D23"})
        ui.alerts = False
        now = app.datetime.now()
        with patch.object(ui, "notify") as notice:
            ui.passage("ZZZ1234", "Entrada", now)
            self.assertTrue(ui.outbox.empty())
            ui.passage("ABC1234", "Entrada", now)
            notice.assert_called_once()
        channel, message = ui.outbox.get_nowait()
        self.assertEqual(channel, "-100123456789")
        self.assertIn("ABC1234", message)
        self.assertNotIn(token, message)
        ui.telegram_enabled = False
        ui.passage("ABC1234", "Entrada", now)
        self.assertTrue(ui.outbox.empty())

    def test_telegram(self):
        import alerts, json

        with self.assertRaises(ValueError):
            alerts.plates("AB12345")
        with self.assertRaises(ValueError):
            alerts.credentials("https://invalid", "bad")
        with patch("alerts.urllib.request.build_opener") as build:
            client = build.return_value
            response = client.open.return_value.__enter__.return_value
            response.read.return_value = b'{"ok":true}'
            alerts.send("@canal", "123:" + "x" * 32, "teste")
            request = client.open.call_args.args[0]
            self.assertEqual(
                json.loads(request.data), {"chat_id": "@canal", "text": "teste"}
            )
            response.read.return_value = b'{"ok":false}'
            with self.assertRaises(OSError):
                alerts.send("@canal", "123:" + "x" * 32, "teste")

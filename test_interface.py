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
        channel, message, photo = ui.outbox.get_nowait()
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

    def test_confirming_frame_and_history(self):
        from types import SimpleNamespace as Obj

        ui = self.ui
        ui.watch = {"ABC1234"}
        ui.telegram_enabled = ui.save_photo = ui.send_photo = True
        ui.channel = "@canal"
        frame = np.zeros((200, 400, 3), dtype=np.uint8)
        cam = Obj(name="Pista", frame=None)
        result = Obj(detection=Obj(bounding_box=Obj(x1=20, y1=40, x2=80, y2=60)))
        ui.confirmed(
            ui.h,
            cam,
            (app.datetime.now(), frame),
            (0.5, 0.25, 1, 1),
            result,
            "ABC1234",
            0.97,
        )
        ui.tick()
        _, text, jpeg = ui.outbox.get_nowait()
        self.assertIn("97.0%", text)
        self.assertEqual(ui.h.photo(ui.record()[0]), jpeg)
        image = app.cv2.imdecode(np.frombuffer(jpeg, np.uint8), 1)
        self.assertEqual(image.shape, frame.shape)
        self.assertGreater(image[88, 250, 1], 180)
        self.assertFalse(frame.any())
        self.assertFalse(ui.view_photo.isHidden())
        with patch.object(ui, "open_dialog") as popup:
            ui.show_photo()
            popup.assert_called_once()
        ui.save_photo = False
        ui.highlight = False
        ui.confirmed(
            ui.h, cam, (app.datetime.now(), frame), None, result, "ABC1234", 0.97
        )
        ui.tick()
        _, _, jpeg = ui.outbox.get_nowait()
        self.assertFalse(app.cv2.imdecode(np.frombuffer(jpeg, np.uint8), 1).any())
        self.assertEqual(
            ui.h.db.execute("select count(*) from photos").fetchone()[0], 1
        )
        with patch("alerts.snapshot") as snap:
            ui.confirmed(
                ui.h, cam, (app.datetime.now(), frame), None, result, "ABC9999", 0.97
            )
            snap.assert_not_called()

    def test_photo_retention(self):
        from datetime import timedelta

        h = self.ui.h
        for age in (89, 91, 101):
            event = h.add(
                app.datetime.now() - timedelta(days=age), "Pista", "ABC1234", 0.98
            )
            h.save_photo(event, b"jpg")
        h.prune(False)
        self.assertEqual(h.db.execute("select count(*) from photos").fetchone()[0], 2)
        h.prune(True)
        self.assertEqual(h.db.execute("select count(*) from photos").fetchone()[0], 1)
        self.assertEqual(h.counts(), 2)

    def test_photo_upload_and_fallback(self):
        import alerts, queue
        from email.parser import BytesParser

        with patch("alerts.urllib.request.build_opener") as build:
            client = build.return_value
            client.open.return_value.__enter__.return_value.read.return_value = (
                b'{"ok":true}'
            )
            alerts.send("@canal", "123:" + "x" * 32, "Câmera 1", b"jpeg")
            request = client.open.call_args.args[0]
            self.assertTrue(request.full_url.endswith("/sendPhoto"))
            message = BytesParser().parsebytes(
                b"Content-Type: "
                + request.get_header("Content-type").encode()
                + b"\r\n\r\n"
                + request.data
            )
            self.assertEqual(
                [part.get_payload(decode=True) for part in message.get_payload()],
                [b"@canal", "Câmera 1".encode(), b"jpeg"],
            )
        jobs = queue.Queue()
        jobs.put(("@canal", "alerta", b"jpeg"))
        jobs.put(None)
        with patch("alerts.send", side_effect=[OSError(), None]) as send:
            alerts.deliver(jobs, queue.Queue())
            self.assertEqual(send.call_count, 2)
            self.assertIn("indisponível", send.call_args.args[2])

    def test_network_camera(self):
        import discovery
        from xml.etree import ElementTree

        ElementTree.fromstring(discovery.probe("abc"))
        data = b"<Envelope><RelatesTo>abc</RelatesTo><ProbeMatch><Scopes>onvif://www.onvif.org/name/DVR_Pista</Scopes></ProbeMatch></Envelope>"
        self.assertEqual(discovery.parse(data, "abc"), "DVR Pista")
        self.assertIsNone(discovery.parse(data, "other"))
        self.assertIsNone(discovery.parse(b"broken", "abc"))
        d = app.CameraDialog(self.ui)
        d.fields[2].setText("anterior")
        d.scan_results.put([("192.168.1.20", "DVR")])
        d.scan_done()
        d.select_device(0)
        self.assertEqual(d.fields[0].text(), "192.168.1.20")
        self.assertFalse(d.fields[2].text())
        d.close()
        with patch.object(
            app.keyring,
            "get_password",
            return_value="rtsp://user:dummy@192.168.1.21/cam/realmonitor?channel=1&subtype=0",
        ):
            edit = app.CameraDialog(self.ui, app.Camera("1", "Pista"))
            edit.close()

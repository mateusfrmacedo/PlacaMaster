from unittest import TestCase
from unittest.mock import patch
import cameras as c


class CameraTests(TestCase):
    def test_dvr(self):
        fields = ["192.168.1.20:554", "operador", "a@/ b", "12", "1"]
        source = c.encode(c.INTEL, fields)
        self.assertEqual(c.decode(source), (c.INTEL, source))
        self.assertEqual(c.intel_fields(source), fields)
        self.assertTrue(source.endswith("/cam/realmonitor?channel=12&subtype=1"))

    def test_iphone_url(self):
        for addr in [
            "rtsp://192.168.1.99:8554/live",
            "rtsp://viewer:p%40ss@[::1]:554/a/b?channel=3&subtype=1",
            "rtsp://iphone.local:8554",
        ]:
            source = c.encode(c.RTSP, [" " + addr + " "])
            self.assertEqual(c.decode(source), (c.RTSP, addr))
            with patch.object(c.cv2, "VideoCapture") as capture:
                c.capture(source)
                self.assertEqual(capture.call_args.args[:2], (addr, c.cv2.CAP_FFMPEG))

    def test_invalid(self):
        for addr in [
            "file:///path",
            "http://example.com",
            "rtsp:///test",
            "rtsp://host:66000/live",
            "rtsp://host:bad",
            "rtsp://x y",
        ]:
            with self.assertRaises(ValueError):
                c.encode(c.RTSP, [addr])

    def test_stable_device(self):
        for kind in (c.USB, c.IPHONE):
            with patch.object(c, "KINDS", (c.USB, c.IPHONE)):
                source = c.encode(kind, [], "wanted")
                with patch.object(
                    c,
                    "devices",
                    return_value=[
                        c.Device("A", "other", 0, 1200),
                        c.Device("B", "wanted", 3, 1200, kind == c.IPHONE),
                    ],
                ), patch.object(c.cv2, "VideoCapture") as capture:
                    c.capture(source)
                    capture.assert_called_once_with(3, 1200)
                with patch.object(c, "devices", return_value=[]), self.assertRaises(
                    LookupError
                ):
                    c.capture(source)

    def test_preview_cleanup(self):
        for success in (True, False):
            with patch.object(c, "capture") as open_camera:
                stream = open_camera.return_value
                stream.read.return_value = (success, "frame")
                if success:
                    self.assertEqual(c.preview("test"), "frame")
                else:
                    with self.assertRaises(ValueError):
                        c.preview("test")
                stream.release.assert_called_once()

import hashlib, io, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import updater


class Updates(unittest.TestCase):
    def setUp(self):
        self.asset = dict(
            name=updater.SETUP,
            state="uploaded",
            size=3,
            digest="sha256:" + hashlib.sha256(b"abc").hexdigest(),
            browser_download_url=f"https://github.com/{updater.REPO}/releases/download/v0.10.0/{updater.SETUP}",
        )
        self.data = dict(tag_name="v0.10.0", assets=[self.asset])

    def test_versions(self):
        self.assertIsNotNone(updater.parse(self.data, "0.9.0"))
        for v in ("0.10.0", "1.0.0"):
            self.assertIsNone(updater.parse(self.data, v))
        for flag in ("draft", "prerelease"):
            self.assertIsNone(updater.parse(dict(self.data, **{flag: True}), "0.1.0"))

    def test_foreign_source(self):
        self.asset["browser_download_url"] = "https://example.com/setup.exe"
        with self.assertRaises(ValueError):
            updater.parse(self.data, "0.1.0")

    def test_download(self):
        release = updater.parse(self.data, "0.1.0")
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for payload in (b"ab", b"abd", b"abcd"):
                with patch.object(
                    updater, "fetch", return_value=io.BytesIO(payload)
                ), self.assertRaises(ValueError):
                    updater.download(release, folder, lambda n: None)
                self.assertEqual(list(folder.iterdir()), [])
            with patch.object(updater, "fetch", return_value=io.BytesIO(b"abc")):
                self.assertEqual(
                    updater.download(release, folder, lambda n: None).read_bytes(),
                    b"abc",
                )

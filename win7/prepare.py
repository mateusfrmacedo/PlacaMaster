"""Prepare a disposable checkout for the Win7 build, keeping modern sources untouched."""

import hashlib
import shutil
import urllib.request
from pathlib import Path

stage = Path("legacy-build")
stage.mkdir()
for path in Path(".").glob("*.py"):
    code = path.read_text("utf-8")
    code = code.replace("PySide6", "PySide2").replace(
        "from PySide2.QtGui import QShortcut, QCursor",
        "from PySide2.QtWidgets import QShortcut\nfrom PySide2.QtGui import QCursor",
    )
    code = (
        code.replace(".exec(", ".exec_(")
        .replace("e.position()", "e.pos()")
        .replace("from fast_alpr import ALPR", "from engine import ALPR")
    )
    code = code.replace("Configurações   ·   v", "Windows 7   ·   v")
    if path.name == "test_interface.py":
        code = code.replace(
            "    def setUp(self):",
            "    def enterContext(self, ctx):\n        self.addCleanup(ctx.stop)\n        return ctx.start()\n\n    def setUp(self):",
        )
    if path.name == "updater.py":
        code = code.replace(
            '"PlacaMaster-Setup.exe"', '"PlacaMaster-Win7-x64-Setup.exe"'
        )
        code = code.replace(
            'asset = next(a for a in data["assets"] if a["name"] == SETUP)',
            'asset = next((a for a in data["assets"] if a["name"] == SETUP), None)\n    if asset is None: return',
        )
    (stage / path.name).write_text(code, encoding="utf-8")
shutil.copytree("assets", stage / "assets")
for p in Path(".").glob("placa-*.png"):
    shutil.copy(p, stage)
shutil.copy("win7/engine.py", stage)
setup = (
    Path("setup.iss")
    .read_text("utf-8")
    .replace("PlacaMaster", "PlacaMaster-Win7-x64")
    .replace("assets\\PlacaMaster-Win7-x64.ico", "assets\\PlacaMaster.ico")
    .replace("[Setup]", "[Setup]\nMinVersion=6.1sp1")
)
(stage / "setup.iss").write_text(setup, encoding="utf-8-sig")
(stage / "models").mkdir()
for name, url, digest in [
    (
        "reader",
        "https://github.com/ankandrew/cnn-ocr-lp/releases/download/arg-plates/cct_xs_v2_global.onnx",
        "8031afb5fdc6b4d80462c9d542f1284ebd2cfddf5dbacd62609848d7e2855f44",
    ),
    (
        "detector",
        "https://github.com/ankandrew/open-image-models/releases/download/assets/yolo-v9-t-384-license-plates-end2end.onnx",
        "888397b96d761c89db40bc9c305838e8652660f5e282c2cadebbe8d2951a77a8",
    ),
]:
    with urllib.request.urlopen(url, timeout=90) as f:
        data = f.read()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Modelo inesperado: " + name)
    (stage / "models" / (name + ".onnx")).write_bytes(data)

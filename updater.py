"""Atualizações estáveis do repositório oficial."""

import sys
import hashlib
import json
import re
import tempfile
import urllib.request
from pathlib import Path

from version import VERSION

REPO = "mateusfrmacedo/PlacaMaster"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
SETUP = (
    "PlacaMaster-Apple-Silicon.dmg"
    if sys.platform == "darwin"
    else "PlacaMaster-Setup.exe"
)


def number(version):
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("Versão inválida")
    return tuple(map(int, version.split(".")))


def parse(data, current=VERSION):
    tag = data["tag_name"]
    if data.get("draft") or data.get("prerelease") or not tag.startswith("v"):
        return
    if number(tag[1:]) <= number(current):
        return
    asset = next(a for a in data["assets"] if a["name"] == SETUP)
    url = f"https://github.com/{REPO}/releases/download/{tag}/{SETUP}"
    if (
        asset["browser_download_url"] != url
        or asset["state"] != "uploaded"
        or not 0 < asset["size"] <= 512 * 1024**2
        or not re.fullmatch("sha256:[a-f0-9]{64}", asset.get("digest") or "")
    ):
        raise ValueError("Instalador inválido")
    return dict(
        version=tag,
        url=url,
        size=asset["size"],
        digest=asset["digest"],
        notes=(data.get("body") or "").split("**Full Changelog**")[0].strip()[:600],
    )


def fetch(url):
    return urllib.request.urlopen(
        urllib.request.Request(url, headers={"User-Agent": f"PlacaMaster/{VERSION}"}),
        timeout=25,
    )


def latest():
    with fetch(API) as response:
        return parse(json.load(response))


def download(release, folder, progress):
    folder.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    size = 0
    path = None
    try:
        with fetch(release["url"]) as response, tempfile.NamedTemporaryFile(
            dir=folder, prefix="PlacaMaster-", suffix=Path(SETUP).suffix, delete=False
        ) as file:
            path = Path(file.name)
            while chunk := response.read(1024 * 512):
                size += len(chunk)
                if size > release["size"]:
                    raise ValueError("Tamanho incorreto")
                digest.update(chunk)
                file.write(chunk)
                progress(size * 100 // release["size"])
        if (
            size != release["size"]
            or "sha256:" + digest.hexdigest() != release["digest"]
        ):
            raise ValueError("Arquivo corrompido")
        return path
    except Exception:
        if path:
            path.unlink(missing_ok=True)
        raise

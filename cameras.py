"""Cadastro e captura das fontes da grade. Nunca registrar URLs com credenciais."""

import json
import re
import sys
from dataclasses import dataclass
from urllib.parse import urlsplit, parse_qs, unquote

import cv2
from core import url

MAC = sys.platform == "darwin"
INTEL = "Intelbras"
RTSP = "RTSP personalizado"
USB = "Webcam USB"
IPHONE = "Câmera de Continuidade"
KINDS = (INTEL, RTSP, USB, IPHONE) if MAC else (INTEL, RTSP, USB)


@dataclass(frozen=True)
class Device:
    name: str
    uid: str
    index: int
    backend: int
    continuity: bool = False


def devices():
    if MAC:
        import AVFoundation as av

        # Mesma ordem do backend AVFoundation do OpenCV.
        cameras = [
            d
            for media in (av.AVMediaTypeVideo, av.AVMediaTypeMuxed)
            for d in av.AVCaptureDevice.devicesWithMediaType_(media)
        ]
        result = []
        for i, d in enumerate(sorted(cameras, key=lambda d: str(d.uniqueID()))):
            name = str(d.localizedName())
            phone = (
                bool(getattr(d, "isContinuityCamera", lambda: False)())
                or "iphone" in name.lower()
            )
            result.append(
                Device(name, str(d.uniqueID()), i, cv2.CAP_AVFOUNDATION, phone)
            )
        return result
    from cv2_enumerate_cameras import enumerate_cameras

    backend = (
        cv2.CAP_MSMF if cv2.videoio_registry.hasBackend(cv2.CAP_MSMF) else cv2.CAP_DSHOW
    )
    return [
        Device(str(d.name), str(d.path), d.index, backend)
        for d in enumerate_cameras(backend)
        if d.path
    ]


def rtsp_url(value):
    value = value.strip()
    try:
        parts = urlsplit(value)
        if (
            parts.scheme == "rtsp"
            and parts.hostname
            and parts.port != 0
            and not re.search(r"[\s\x00-\x1f]", value)
            and not parts.fragment
        ):
            return value
    except ValueError:
        pass
    raise ValueError(
        "Cole a URL RTSP completa, incluindo rtsp://, porta e caminho quando informados."
    )


def encode(kind, fields, uid=None):
    if kind == INTEL:
        h, u, p, ch, s = fields
        if not (
            re.fullmatch(r"[a-zA-Z0-9.-]+(:[0-9]{1,5})?", h)
            and u
            and p
            and ch.isdecimal()
            and int(ch) > 0
            and s in ("0", "1")
        ):
            raise ValueError("Confira IP, usuário, senha, canal e fluxo.")
        return rtsp_url(url(h, u, p, ch, s))
    if kind == RTSP:
        return json.dumps([kind, rtsp_url(fields[0])], ensure_ascii=False)
    if kind not in KINDS or not uid:
        raise ValueError("Selecione um dispositivo disponível.")
    return json.dumps([kind, uid], ensure_ascii=False)


def decode(source):
    # Versões anteriores guardavam o RTSP da Intelbras diretamente no cofre.
    if source.startswith("rtsp://"):
        return INTEL, source
    kind, value = json.loads(source)
    if kind not in KINDS:
        raise ValueError("Fonte incompatível")
    return kind, value


def intel_fields(value):
    parts = urlsplit(value)
    query = parse_qs(parts.query)
    return [
        parts.netloc.rsplit("@", 1)[-1],
        unquote(parts.username or ""),
        unquote(parts.password or ""),
        query.get("channel", ["1"])[0],
        query.get("subtype", ["0"])[0],
    ]


def capture(source):
    kind, value = decode(source)
    if kind in (INTEL, RTSP):
        return cv2.VideoCapture(
            rtsp_url(value),
            cv2.CAP_FFMPEG,
            [
                cv2.CAP_PROP_OPEN_TIMEOUT_MSEC,
                6000,
                cv2.CAP_PROP_READ_TIMEOUT_MSEC,
                6000,
            ],
        )
    device = next(
        (d for d in devices() if d.uid == value and d.continuity == (kind == IPHONE)),
        None,
    )
    if not device:
        raise LookupError("Dispositivo desconectado")
    return cv2.VideoCapture(device.index, device.backend)


def preview(source):
    """Lê apenas o primeiro quadro, sem registrar passagem ou executar OCR."""
    cap = capture(source)
    try:
        ok, image = cap.read()
        if not ok or image is None:
            raise ValueError("Sem vídeo")
        return image
    finally:
        cap.release()

"""Alertas locais e envio opcional de passagens confirmadas."""

import json
import uuid
import cv2
import zoom
import re
import threading
import urllib.request

import keyring
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QDialog, QLineEdit, QPlainTextEdit, QCheckBox
from theme import button, label, layout

KEY = ("PlacaMaster", "telegram-bot")


def plates(text):
    result = set()
    for raw in re.split(r"[,;\n]+", text):
        if not raw.strip():
            continue
        plate = raw.strip().upper().replace("-", "").replace(" ", "")
        if not re.fullmatch("[A-Z]{3}[0-9][A-Z0-9][0-9]{2}", plate):
            raise ValueError("Placa inválida: " + raw[:20])
        result.add(plate)
    return result


def credentials(channel, token):
    if not re.fullmatch(r"@[A-Za-z][A-Za-z0-9_]{4,31}|-100[0-9]+", channel):
        raise ValueError("Informe @canal ou o ID numérico iniciado por -100.")
    if not token:
        token = keyring.get_password(*KEY) or ""
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]{20,}", token):
        raise ValueError("Confira o token do bot.")
    return token


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


PHOTO_OPTIONS = (
    ("send_photo", "Enviar foto completa ao Telegram", True),
    ("highlight", "Destacar a placa em verde", True),
    ("save_photo", "Salvar fotos dos alertas no histórico", False),
    ("expire_photo", "Excluir fotos locais após 90 dias", True),
)


def snapshot(frame, area, box, highlight):
    """Map the detector's crop coordinates back to the untouched camera frame."""
    height, width = frame.shape[:2]
    if highlight:
        x, y, r, b = zoom.bounds(area, width, height)
        left, top = max(x, x + int(box.x1)), max(y, y + int(box.y1))
        right, bottom = min(r, x + int(box.x2)), min(b, y + int(box.y2))
        if left >= right or top >= bottom:
            raise ValueError("Placa fora do quadro")
        frame = frame.copy()
        stroke = max(2, round(max(height, width) / 520))
        cv2.rectangle(
            frame,
            (left - stroke, top - stroke),
            (right + stroke, bottom + stroke),
            (0, 255, 70),
            stroke,
            cv2.LINE_AA,
        )
    # Preserve the whole scene while staying within Telegram's photo limits.
    if width + height > 9900:
        scale = 9900 / (width + height)
        frame = cv2.resize(
            frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA
        )
    for quality in (91, 78, 60):
        ok, data = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
        if ok and data.nbytes < 10_000_000:
            return data.tobytes()
    raise ValueError("Imagem grande demais")


def send(channel, token, text, photo=None):
    token = credentials(channel, token)
    if photo:
        method = "sendPhoto"
        boundary = uuid.uuid4().hex
        content_type = "multipart/form-data; boundary=" + boundary
        data = (
            (
                f'--{boundary}\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\n{channel}\r\n'
                f'--{boundary}\r\nContent-Disposition: form-data; name="caption"\r\n\r\n{text[:500]}\r\n'
                f'--{boundary}\r\nContent-Disposition: form-data; name="photo"; filename="passagem.jpg"\r\n'
                "Content-Type: image/jpeg\r\n\r\n"
            ).encode()
            + photo
            + f"\r\n--{boundary}--\r\n".encode()
        )
    else:
        method = "sendMessage"
        content_type = "application/json"
        data = json.dumps({"chat_id": channel, "text": text}).encode()
    request = urllib.request.Request(
        "https://api.telegram.org/bot" + token + "/" + method,
        data=data,
        headers={"Content-Type": content_type},
    )
    with urllib.request.build_opener(NoRedirect()).open(
        request, timeout=25 if photo else 10
    ) as response:
        if json.load(response).get("ok") is not True:
            raise OSError("Envio recusado")


def deliver(outbox, events):
    while True:
        job = outbox.get()
        if job is None:
            return
        try:
            channel, text, photo = job
            if photo:
                try:
                    send(channel, "", text, photo)
                except Exception:
                    send(channel, "", text + "\nFoto indisponível.")
            else:
                send(channel, "", text)
        except Exception:
            events.put(
                (
                    "telegram_error",
                    "Falha no Telegram. Confira o canal e as permissões.",
                )
            )


class AlertsDialog(QDialog):
    tested = Signal(bool)

    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self.setWindowTitle("Alertas de placas")
        self.setMinimumWidth(460)
        box = layout(self, vertical=True, pad=20, gap=9)
        top = layout()
        box.addLayout(top)
        top.addWidget(label("Alertas de placas", "heading"))
        top.addStretch()
        record = host.record()
        if record:
            self.selected = record[3]
            top.addWidget(
                button(
                    "plus",
                    "Incluir placa selecionada",
                    self.add_plate,
                    self.selected,
                    "secondary",
                )
            )
        box.addWidget(
            label("Uma placa por linha. Apague todas para parar os alertas.", "quiet")
        )
        self.watch = QPlainTextEdit()
        self.watch.setPlaceholderText("ABC1D23\nABC1234")
        self.watch.setPlainText("\n".join(sorted(host.watch)))
        self.watch.setFixedHeight(84)
        box.addWidget(self.watch)
        self.enabled = QCheckBox("Enviar alertas ao Telegram")
        self.enabled.setChecked(host.telegram_enabled)
        box.addWidget(self.enabled)
        self.channel = QLineEdit(host.channel)
        self.channel.setPlaceholderText("@canal ou ID privado (−100…)")
        box.addWidget(self.channel)
        self.token = QLineEdit()
        self.token.setEchoMode(QLineEdit.Password)
        self.token.setPlaceholderText("Token do BotFather · vazio mantém a chave salva")
        box.addWidget(self.token)
        self.photo_options = {}
        for key, title, _ in PHOTO_OPTIONS:
            option = QCheckBox(title)
            option.setChecked(getattr(host, key))
            self.photo_options[key] = option
            box.addWidget(option)
        info = label(
            "Use um canal privado. A foto inclui toda a cena, mesmo com zoom. O teste envia apenas texto.",
            "quiet",
        )
        info.setWordWrap(True)
        box.addWidget(info)
        self.feedback = label("", "warning")
        self.feedback.setWordWrap(True)
        self.feedback.hide()
        box.addWidget(self.feedback)
        row = layout()
        box.addLayout(row)
        self.test_btn = button(
            "bell", "Enviar mensagem de teste", self.test, "Enviar teste", "secondary"
        )
        row.addWidget(self.test_btn)
        row.addStretch()
        row.addWidget(button(None, "Cancelar", self.reject, "Cancelar", "secondary"))
        self.save_btn = button(
            "check", "Salvar alertas", self.save, "Salvar", "primary"
        )
        row.addWidget(self.save_btn)
        self.tested.connect(self.result)

    def add_plate(self):
        self.watch.appendPlainText(self.selected)

    def message(self, text):
        self.feedback.setText(text)
        self.feedback.show()

    def test(self):
        channel = self.channel.text().strip()
        try:
            token = credentials(channel, self.token.text().strip())
        except ValueError as exc:
            return self.message(str(exc))
        except Exception:
            return self.message("Falha ao acessar o cofre do sistema.")
        self.test_btn.setEnabled(False)
        self.save_btn.setEnabled(False)
        self.message("Enviando teste…")

        def run():
            try:
                send(channel, token, "Teste de alertas de placas. Canal conectado.")
                ok = True
            except Exception:
                ok = False
            try:
                self.tested.emit(ok)
            except RuntimeError:
                pass

        threading.Thread(target=run, daemon=True).start()

    def result(self, ok):
        self.test_btn.setEnabled(True)
        self.save_btn.setEnabled(True)
        self.message(
            "Teste enviado. Salve para aplicar."
            if ok
            else "Falha no envio. Confira o token, o canal e as permissões."
        )

    def save(self):
        channel = self.channel.text().strip()
        token = self.token.text().strip()
        enabled = self.enabled.isChecked()
        try:
            watch = plates(self.watch.toPlainText())
            if enabled or token:
                verified = credentials(channel, token)
                if token:
                    keyring.set_password(*KEY, verified)
        except ValueError as exc:
            return self.message(str(exc))
        except Exception:
            return self.message("Falha ao acessar o cofre do sistema.")
        host = self.host
        for key, option in self.photo_options.items():
            setattr(host, key, option.isChecked())
            host.prefs.setValue(key, option.isChecked())
        host.watch = watch
        host.channel = channel
        host.telegram_enabled = enabled
        host.prefs.setValue("watch", ",".join(sorted(watch)))
        host.prefs.setValue("channel", channel)
        host.prefs.setValue("telegram", enabled)
        host.prefs.sync()
        self.accept()

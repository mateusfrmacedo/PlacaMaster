"""Alertas locais e envio opcional de passagens confirmadas."""

import json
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


def send(channel, token, text):
    token = credentials(channel, token)
    request = urllib.request.Request(
        "https://api.telegram.org/bot" + token + "/sendMessage",
        data=json.dumps({"chat_id": channel, "text": text}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.build_opener(NoRedirect()).open(
        request, timeout=10
    ) as response:
        if json.load(response).get("ok") is not True:
            raise OSError("Envio recusado")


def deliver(outbox, events):
    while True:
        job = outbox.get()
        if job is None:
            return
        try:
            send(job[0], "", job[1])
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
        box = layout(self, vertical=True, pad=22, gap=12)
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
        self.watch.setFixedHeight(118)
        box.addWidget(self.watch)
        box.addWidget(
            label("Cada nova passagem da lista gera um aviso visual e sonoro.", "quiet")
        )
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
        info = label(
            "Use um canal privado. O bot precisa poder publicar. Apenas placa, câmera, data e hora serão enviadas.",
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
        host.watch = watch
        host.channel = channel
        host.telegram_enabled = enabled
        host.prefs.setValue("watch", ",".join(sorted(watch)))
        host.prefs.setValue("channel", channel)
        host.prefs.setValue("telegram", enabled)
        host.prefs.sync()
        self.accept()

import os, uuid, webbrowser, threading, queue
from datetime import datetime
import keyring
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QWidget,
    QFormLayout,
    QComboBox,
    QLineEdit,
    QMessageBox,
    QInputDialog,
    QDateEdit,
)
import cameras as cam
from theme import label, button, layout, pixframe, icon
from core import FIELDS
from badges import badge


def confirm(parent, title, prompt):
    return (
        QMessageBox.question(
            parent, title, prompt, QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        == QMessageBox.Yes
    )


class CameraDialog(QDialog):
    def __init__(self, host, camera=None):
        super().__init__(host)
        self.host = host
        self.camera = camera
        self.setWindowTitle("Configurar câmera" if camera else "Adicionar câmera")
        self.setMinimumWidth(490)
        self.id = camera.id if camera else uuid.uuid4().hex
        self.initial = (cam.INTEL, "")
        self.box = layout(self, vertical=True, pad=24, gap=15)
        self.box.addWidget(label(self.windowTitle(), "heading"))
        self.name = QLineEdit(camera.name if camera else "")
        self.name.setPlaceholderText("Ex. Entrada")
        self.kind = QComboBox()
        self.kind.addItems(cam.KINDS)
        self.form = QFormLayout()
        self.form.setSpacing(10)
        self.form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.form.addRow("Nome", self.name)
        self.form.addRow("Fonte", self.kind)
        self.box.addLayout(self.form)
        self.feedback = label("", "warning")
        self.feedback.setWordWrap(True)
        self.feedback.hide()
        self.box.addWidget(self.feedback)
        actions = layout()
        if camera:
            actions.addWidget(
                button("trash-2", "Remover câmera", self.remove, kind="danger")
            )
        actions.addStretch()
        self.test = button("video", "Testar conexão", self.preview, "Testar conexão")
        actions.addWidget(self.test)
        actions.addWidget(
            button("check", "Salvar câmera", self.save, "Salvar", "primary")
        )
        self.box.addLayout(actions)
        self.results = queue.Queue()
        self.poll = QTimer(self, interval=100)
        self.poll.timeout.connect(self.result)
        if camera:
            try:
                self.initial = cam.decode(keyring.get_password("PlacaMaster", self.id))
            except Exception:
                QMessageBox.warning(
                    self,
                    "Conexão",
                    "Não foi possível ler a conexão salva. Preencha os campos para substituí-la.",
                )
        self.kind.setCurrentText(self.initial[0])
        self.kind.currentTextChanged.connect(self.render)
        self.render()

    def render(self):
        self.feedback.hide()
        while self.form.rowCount() > 2:
            self.form.removeRow(2)
        self.fields = []
        kind = self.kind.currentText()
        value = self.initial[1] if self.initial[0] == kind else ""
        if kind == cam.INTEL:
            values = cam.intel_fields(value) if value else ["", "", "", "1", "0"]
            for name, default in zip(
                ["IP ou host:porta", "Usuário", "Senha", "Canal DVR", "Fluxo"], values
            ):
                if name == "Fluxo":
                    field = QComboBox()
                    field.addItems(["Principal (0)", "Extra (1)"])
                    field.setCurrentIndex(int(default))
                else:
                    field = QLineEdit(default)
                    if name == "Senha":
                        field.setEchoMode(QLineEdit.Password)
                    if name == "IP ou host:porta":
                        field.setPlaceholderText("192.168.1.20:554")
                self.fields.append(field)
                self.form.addRow(name, field)
        elif kind == cam.RTSP:
            field = QLineEdit(value)
            field.setPlaceholderText("rtsp://192.168.1.35:8554/live")
            field.setEchoMode(QLineEdit.Password)
            self.fields.append(field)
            row = layout()
            row.addWidget(field, 1)

            def toggle():
                hidden = field.echoMode() == QLineEdit.Password
                field.setEchoMode(QLineEdit.Normal if hidden else QLineEdit.Password)
                eye.setIcon(icon("eye-off" if hidden else "eye"))
                eye.setToolTip("Ocultar URL" if hidden else "Mostrar URL")

            eye = button("eye", "Mostrar URL", toggle)
            row.addWidget(eye)
            row.addWidget(
                button(
                    "clipboard",
                    "Colar URL",
                    lambda: field.setText(QApplication.clipboard().text().strip()),
                )
            )
            self.form.addRow("URL RTSP", row)
            self.form.addRow(
                label(
                    "Inicie a transmissão no celular e cole o endereço completo.",
                    "quiet",
                )
            )
        else:
            self.picker = QComboBox()
            self.picker.setMinimumWidth(245)
            self.picker.setSizeAdjustPolicy(
                QComboBox.AdjustToMinimumContentsLengthWithIcon
            )
            row = layout()
            row.addWidget(self.picker, 1)
            row.addWidget(button("refresh-cw", "Atualizar lista", self.reload))
            self.form.addRow("Dispositivo", row)
            self.form.addRow(
                label(
                    (
                        "Aproxime o iPhone do Mac e ative a Câmera de Continuidade."
                        if kind == cam.IPHONE
                        else "Permita o acesso à câmera nas configurações do sistema."
                    ),
                    "quiet",
                )
            )
            self.reload()
        QTimer.singleShot(0, self.adjustSize)

    def reload(self):
        self.picker.clear()
        self.picker.setPlaceholderText("Nenhum dispositivo encontrado")
        try:
            for d in cam.devices():
                if d.continuity == (self.kind.currentText() == cam.IPHONE):
                    self.picker.addItem(d.name, d.uid)
            if self.picker.count():
                self.picker.setPlaceholderText("Selecione uma câmera")
                self.picker.setCurrentIndex(
                    0
                    if self.picker.count() == 1 and not self.camera
                    else self.picker.findData(self.initial[1])
                )
        except Exception:
            self.message("Não foi possível listar as câmeras. Confira as permissões.")

    def message(self, text):
        self.feedback.setText(text)
        self.feedback.show()
        self.adjustSize()

    def source(self):
        fields = [
            str(f.currentIndex()) if isinstance(f, QComboBox) else f.text()
            for f in self.fields
        ]
        return cam.encode(
            self.kind.currentText(),
            fields,
            None if fields else self.picker.currentData(),
        )

    def preview(self):
        try:
            source = self.source()
        except ValueError as exc:
            return self.message(str(exc))
        self.test.setEnabled(False)
        self.message("Conectando…")
        self.poll.start()

        def read():
            try:
                current = self.camera and self.camera.frame
                frame = (
                    current[1]
                    if current and cam.decode(source) == self.initial
                    else cam.preview(source)
                )
                self.results.put((source, frame))
            except Exception:
                self.results.put((source, None))

        threading.Thread(target=read, daemon=True).start()

    def result(self):
        if self.results.empty():
            return
        self.poll.stop()
        self.test.setEnabled(True)
        source, frame = self.results.get()
        self.feedback.hide()
        try:
            if self.source() != source:
                return
        except ValueError:
            return
        if frame is None:
            return self.message(
                "Sem vídeo. Confira o endereço, a rede e o acesso à câmera."
            )
        h, w = frame.shape[:2]
        self.feedback.setAlignment(Qt.AlignCenter)
        self.feedback.setPixmap(
            QPixmap.fromImage(pixframe(frame)).scaled(
                425, 200, Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
        )
        self.feedback.show()
        self.test.setText(f"{w} × {h} px")
        self.adjustSize()

    def remove(self):
        if not confirm(self, "Remover câmera", f"Remover {self.camera.name} da grade?"):
            return
        try:
            keyring.delete_password("PlacaMaster", self.id)
        except keyring.errors.PasswordDeleteError:
            pass
        except Exception:
            return self.message("Não foi possível excluir a conexão do cofre.")
        self.host.remove_camera(self.camera)
        self.accept()

    def save(self):
        name = self.name.text().strip()
        if not name:
            return self.message("Informe um nome para a câmera.")
        try:
            source = self.source()
        except ValueError as exc:
            return self.message(str(exc))
        try:
            keyring.set_password("PlacaMaster", self.id, source)
        except Exception:
            return self.message("Não foi possível salvar no cofre do sistema.")
        self.host.store_camera(self.id, name, cam.decode(source) != self.initial)
        self.accept()


class VehicleDialog(QDialog):
    def __init__(self, host, record):
        super().__init__(host)
        self.host = host
        self.selected, _, _, self.plate, _, _, *snapshot = record
        self.saved = host.h.vehicle(self.plate)
        self.setWindowTitle("Veículo · " + self.plate)
        self.setMinimumWidth(470)
        box = layout(self, vertical=True, pad=22, gap=18)
        top = layout()
        plate = label("")
        plate.setPixmap(
            QPixmap.fromImage(badge(self.plate)).scaled(
                144, 48, Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
        )
        top.addWidget(plate)
        top.addStretch()
        top.addWidget(
            button(
                "clipboard-copy",
                "Copiar placa e abrir PlacaFipe.com",
                self.open_site,
                "Copiar e abrir PlacaFipe",
            )
        )
        box.addLayout(top)
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form.setSpacing(9)
        self.inputs = []
        for key, val in zip(FIELDS, self.saved or snapshot):
            field = QLineEdit(str(val))
            if key == "Referência":
                field.setPlaceholderText("MM/AAAA")
            form.addRow(key, field)
            self.inputs.append(field)
        box.addLayout(form)
        actions = layout()
        actions.addWidget(button(None, "Consulta paga", self.api, "API paga"))
        actions.addStretch()
        actions.addWidget(
            button("check", "Salvar veículo", self.save, "Salvar veículo", "primary")
        )
        box.addLayout(actions)

    def open_site(self):
        QApplication.clipboard().setText(self.plate)
        if not webbrowser.open("https://placafipe.com/"):
            QMessageBox.information(
                self, "Placa copiada", "Abra placafipe.com e cole a placa."
            )

    def save(self):
        values = [f.text().strip() for f in self.inputs]
        if not any(values[:5]) or (values[5] and not values[6]):
            return QMessageBox.warning(
                self,
                "Cadastro",
                "Informe os dados do veículo e, se houver preço FIPE, a referência.",
            )
        self.host.h.save_vehicle(
            self.plate, values, datetime.now().strftime("%Y-%m"), self.selected
        )
        self.accept()
        self.host.refresh()

    def api(self):
        if self.saved and self.saved[5]:
            return QMessageBox.information(
                self, "FIPE", "Já existe uma cotação salva neste mês."
            )
        provider = (
            "PlacaFipe.com.br" if os.getenv("PLACAFIPE_BR_TOKEN") else "API Placas"
        )
        try:
            token = (
                os.getenv("PLACAFIPE_BR_TOKEN")
                or os.getenv("API_PLACAS_TOKEN")
                or keyring.get_password("PlacaMaster", "api-placas")
            )
        except Exception:
            token = None
        if not token:
            token, ok = QInputDialog.getText(
                self,
                "API Placas",
                "Chave da API Placas para consultas manuais",
                QLineEdit.Password,
            )
            if not ok or not token.strip():
                return
            token = token.strip()
            try:
                keyring.set_password("PlacaMaster", "api-placas", token)
            except Exception:
                QMessageBox.warning(
                    self, "API Placas", "Não foi possível salvar a chave."
                )
        if confirm(
            self,
            "Consulta veicular",
            f"Consultar {self.plate} via {provider}? Uma nova consulta pode gerar cobrança.",
        ):
            self.host.jobs.put((self.plate, token, True, self.selected))
            self.host.notify("Consultando " + self.plate + "…")
            self.accept()

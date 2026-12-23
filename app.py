import os

os.environ["OPENCV_LOG_LEVEL"] = "SILENT"
os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_flags;prefer_tcp"
import math, threading, time, queue, sys, uuid

if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if "--test" in sys.argv and getattr(sys, "frozen", False):
    import traceback

    def report(*args):
        with open("smoke-error.txt", "w") as log:
            traceback.print_exception(*args, file=log)
        os._exit(1)

    sys.excepthook = report
from pathlib import Path

if sys.platform == "darwin" and Path("/etc/ssl/cert.pem").is_file():
    os.environ.setdefault("SSL_CERT_FILE", "/etc/ssl/cert.pem")
if "--test" in sys.argv:
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
import cv2, keyring, cameras, zoom, updater, subprocess
from core import (
    Visits,
    lookup_placafipe,
    History,
    read_plate,
    lookup,
    FIELDS,
    json,
    datetime,
)
from PySide6.QtCore import Qt, QTimer, QDate, QLocale
from PySide6.QtGui import QShortcut, QCursor, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QFrame,
    QDialog,
    QGridLayout,
    QComboBox,
    QDateEdit,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QInputDialog,
    QMenu,
    QMessageBox,
    QFileDialog,
)
from PySide6.QtCore import QSettings
from theme import apply_theme, configure, layout, label, button, icon, fade, MINT
from monitor import Tile, Passage, AreaDialog
from dialogs import CameraDialog, VehicleDialog, confirm
from badges import badge
import alerts

ROOT = (
    Path.home() / "Library" / "Application Support"
    if sys.platform == "darwin"
    else Path(os.getenv("LOCALAPPDATA", Path.home()))
) / "PlacaMaster"
DB = ROOT / "placas.db"


def start(fn, *args):
    threading.Thread(target=fn, args=args, daemon=True).start()


class Camera:
    def __init__(self, id, name, area=None):
        self.area = area
        self.id = id
        self.name = name
        self.frame = None
        self.running = True
        self.state = "Conectando…"
        start(self.capture)

    def capture(self):
        while self.running:
            cap = None
            try:
                source = keyring.get_password("PlacaMaster", self.id)
                if not source:
                    raise ValueError()
                cap = cameras.capture(source)
                last = 0
                while self.running:
                    ok, img = cap.read()
                    if not ok:
                        break
                    if time.monotonic() - last >= 0.1:
                        last = time.monotonic()
                        self.frame = (datetime.now(), img)
                        self.state = "Ao vivo"
            except Exception:
                pass
            finally:
                self.frame = None
                if cap is not None:
                    cap.release()
            self.state = "Sem sinal • reconectando"
            time.sleep(4)


class CameraGrid(QGridLayout):
    """Keep unused space outside the mosaic when feeds share an aspect ratio."""

    ratio = None

    def setGeometry(self, rect):
        if self.ratio and self.count() > 1:
            size = rect.size()
            ratio = self.ratio * self.columnCount() / self.rowCount()
            if size.width() > size.height() * ratio:
                size.setWidth(round(size.height() * ratio))
            else:
                size.setHeight(round(size.width() / ratio))
            center = rect.center()
            rect = rect.adjusted(0, 0, 0, 0)
            rect.setSize(size)
            rect.moveCenter(center)
        super().setGeometry(rect)


class App(QWidget):
    def __init__(self, live=True):
        super().__init__()
        self.setObjectName("monitor")
        self.setWindowTitle("Monitoramento")
        self.setAttribute(Qt.WA_StyledBackground)
        self.resize(1380, 780)
        ROOT.mkdir(parents=True, exist_ok=True)
        self.prefs = QSettings(str(ROOT / "interface.ini"), QSettings.IniFormat)
        light = self.prefs.value("light", False, type=bool)
        apply_theme(QApplication.instance(), light)
        for key, _, default in alerts.PHOTO_OPTIONS:
            # Previously configured destinations were approved for text only.
            if key == "send_photo" and self.prefs.value("telegram", False, type=bool):
                default = False
            setattr(self, key, self.prefs.value(key, default, type=bool))
        self.h = History(DB)
        self.h.prune(self.expire_photo)
        self.q = queue.Queue()
        self.jobs = queue.Queue()
        self.alive = True
        self.cams = {
            i: Camera(i, n, self.h.area(i))
            for i, n in self.h.db.execute("SELECT * FROM cams")
        }
        self.full = None
        self.panel = True
        self.alerts = True
        self.watch = set(
            filter(None, self.prefs.value("watch", "", type=str).split(","))
        )
        self.channel = self.prefs.value("channel", "", type=str)
        self.telegram_enabled = self.prefs.value("telegram", False, type=bool)
        self.outbox = queue.Queue(maxsize=100)
        self.priority_until = 0
        self.page = 0
        self.release = None
        self.today = QDate.currentDate()
        self.outer = layout(self, vertical=True, pad=16, gap=14)
        self.top = QWidget()
        bar = layout(self.top)
        self.logo = logo = label("")
        logo.setPixmap(icon("video", MINT).pixmap(26, 26))
        self.count = label("", "pill")
        self.status = label("", "warning")
        self.settings = button("settings", "Configurações", self.show_settings)
        self.options = QMenu(self)
        self.options.addAction(f"Configurações   ·   v{updater.VERSION}").setEnabled(
            False
        )
        self.options.addSeparator()
        self.up = self.options.addAction(icon("refresh-cw"), "Verificar atualizações")
        self.up.triggered.connect(lambda: self.check_update())
        self.excel = self.options.addAction(
            icon("download"), "Exportar passagens filtradas (.xlsx)"
        )
        self.excel.triggered.connect(self.export)
        self.alert = button("bell", "Silenciar avisos comuns", self.toggle_alert)
        self.side = button("panel-right-close", "Ocultar painel", self.toggle_panel)
        for w in [logo, label("Câmeras", "heading"), self.count, self.status]:
            bar.addWidget(w)
        bar.addStretch()
        for w in [
            self.settings,
            self.alert,
            self.side,
            button(
                "plus",
                "Adicionar câmera",
                lambda: self.open_dialog(CameraDialog(self)),
                "Câmera",
                "primary",
            ),
        ]:
            bar.addWidget(w)
        self.outer.addWidget(self.top)
        self.body = layout(gap=16)
        self.outer.addLayout(self.body, 1)
        self.board = None
        self.sidebar = QFrame()
        self.sidebar.setObjectName("panel")
        self.sidebar.setFixedWidth(396)
        self.body.addWidget(self.sidebar)
        box = layout(self.sidebar, vertical=True, pad=16, gap=12)
        row = layout()
        box.addLayout(row)
        self.total = label("0", "pill")
        self.when = QComboBox()
        self.when.addItems(["Hoje", "Este mês", "Dia", "Mês", "Histórico"])
        row.addWidget(label("Passagens", "heading"))
        row.addWidget(self.total)
        row.addStretch()
        row.addWidget(self.when)
        self.date = QDateEdit(self.today)
        self.date.setCalendarPopup(True)
        box.addWidget(self.date)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Placa ou proprietário")
        self.search.setClearButtonEnabled(True)
        self.search_icon = self.search.addAction(
            icon("search"), QLineEdit.LeadingPosition
        )
        box.addWidget(self.search)
        self.list = QListWidget()
        self.list.setItemDelegate(Passage(self.list))
        self.list.setMouseTracking(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        box.addWidget(self.list, 1)
        self.nav = QWidget()
        nav = layout(self.nav)
        self.prev = button("chevron-left", "Anterior", lambda: self.flip(-1))
        self.next = button("chevron-right", "Próxima", lambda: self.flip(1))
        self.pages = label("", "quiet")
        for w in [self.prev, self.pages, self.next]:
            nav.addWidget(w)
        box.addWidget(self.nav)
        self.detail = label("", "quiet")
        self.detail.setWordWrap(True)
        box.addWidget(self.detail)
        self.view_photo = button(
            "eye", "Ver foto da passagem", self.show_photo, "Ver foto", "secondary"
        )
        box.addWidget(self.view_photo)
        self.options.addSeparator()
        self.watch_action = self.options.addAction(
            icon("bell"), "Alertas de placas e Telegram"
        )
        self.watch_action.triggered.connect(
            lambda: self.open_dialog(alerts.AlertsDialog(self))
        )
        self.light = self.options.addAction("Tema cinza-claro")
        self.light.setCheckable(True)
        self.light.setChecked(light)
        self.light.toggled.connect(self.change_theme)
        self.options.addSeparator()
        self.owner_btn = self.options.addAction("Proprietário")
        self.owner_btn.triggered.connect(self.owner)
        self.fipe = self.options.addAction("Veículo e FIPE")
        self.fipe.triggered.connect(self.vehicle)
        self.options.addSeparator()
        self.options.addAction("Excluir chave da API Placas…", self.forget_token)
        self.options.addSeparator()
        self.options.addAction("creating by mateus").setEnabled(False)
        self.refresh_icons()
        self.list.currentItemChanged.connect(self.details)
        self.list.itemDoubleClicked.connect(
            lambda item: self.search.setText(item.data(Qt.UserRole)[3])
        )
        self.search.textChanged.connect(self.reset)
        self.when.currentIndexChanged.connect(self.reset)
        self.date.dateChanged.connect(self.reset)
        self.toast = QFrame(self)
        self.toast.setObjectName("toast")
        self.toast.setAttribute(Qt.WA_TransparentForMouseEvents)
        line = layout(self.toast, pad=12)
        self.pic = label("")
        self.msg = label("", "strong")
        line.addWidget(self.pic)
        line.addWidget(self.msg)
        self.toast.hide()
        self.expiry = QTimer(self, singleShot=True)
        self.expiry.timeout.connect(lambda: fade(self.toast, 0))
        QShortcut(
            "Esc",
            self,
            activated=lambda: self.toggle_full(self.full) if self.full else None,
        )
        self.grid()
        self.reset()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(100)
        if live:
            start(alerts.deliver, self.outbox, self.q)
            start(self.analyze)
            start(self.enrich)
            if getattr(sys, "frozen", False):
                QTimer.singleShot(5000, self.periodic_check)

    def open_dialog(self, d):
        d.exec()
        d.deleteLater()

    def notify(self, text, plate=None):
        self.pic.setVisible(bool(plate))
        if plate:
            self.pic.setPixmap(
                QPixmap.fromImage(badge(plate)).scaledToWidth(
                    120, Qt.SmoothTransformation
                )
            )
        self.msg.setText(text[:100])
        self.toast.adjustSize()
        self.toast.move(
            max(8, (self.board.width() - self.toast.width()) // 2),
            self.height() - self.toast.height() - 30,
        )
        self.toast.show()
        self.toast.raise_()
        fade(self.toast, 1)
        self.expiry.start(3400)

    def show_photo(self):
        row = self.record()
        if not row:
            return
        jpeg = self.h.photo(row[0])
        if not jpeg:
            return self.notify("Foto indisponível.")
        pix = QPixmap()
        if not pix.loadFromData(jpeg):
            return self.notify("Erro ao abrir a foto.")
        dialog = QDialog(self)
        dialog.setWindowTitle(f"{row[3]} · {row[2]} · {row[1]:%d/%m/%Y %H:%M:%S}")
        image = label("")
        size = self.screen().availableGeometry().size() * 0.85
        image.setPixmap(pix.scaled(size, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        layout(dialog, pad=8).addWidget(image)
        self.open_dialog(dialog)

    def passage(self, plate, camera, stamp, photo=None, score=None):
        if plate not in self.watch:
            if self.alerts and time.monotonic() >= self.priority_until:
                self.notify(camera, plate)
            return
        self.priority_until = time.monotonic() + 9
        self.notify("Alerta · " + camera + " · " + stamp.strftime("%H:%M:%S"), plate)
        self.expiry.start(9000)
        QApplication.beep()
        QApplication.alert(self, 9000)
        if self.telegram_enabled:
            text = f"Alerta de placa · {plate}\n{camera}\n{stamp:%d/%m/%Y %H:%M:%S}"
            try:
                if score is not None:
                    text += f"\nConfiança: {score:.1%}"
                if self.send_photo and not photo:
                    text += "\nFoto indisponível."
                self.outbox.put_nowait(
                    (self.channel, text, photo if self.send_photo else None)
                )
            except queue.Full:
                self.q.put(
                    ("telegram_error", "Fila do Telegram cheia. Alerta não enviado.")
                )

    def toggle_alert(self):
        self.alerts = not self.alerts
        self.alert.setIcon(icon("bell" if self.alerts else "bell-off"))
        self.alert.setToolTip(
            "Silenciar avisos comuns" if self.alerts else "Mostrar avisos comuns"
        )

    def toggle_panel(self):
        self.panel = not self.panel
        self.sidebar.setVisible(self.panel and not self.full)
        self.side.setIcon(
            icon("panel-right-close" if self.panel else "panel-right-open")
        )
        self.side.setToolTip("Ocultar painel" if self.panel else "Mostrar painel")

    def toggle_full(self, cam):
        if self.full:
            self.full = None
            if not self.was_full:
                if self.was_max:
                    self.showMaximized()
                else:
                    self.showNormal()
        else:
            self.was_max = self.isMaximized()
            self.was_full = self.isFullScreen()
            self.full = cam
            self.showFullScreen()
        self.grid()

    def grid(self):
        if self.board:
            self.body.removeWidget(self.board)
            self.board.hide()
            self.board.deleteLater()
        self.board = QFrame()
        self.body.insertWidget(0, self.board, 1)
        self.top.setVisible(not self.full)
        self.sidebar.setVisible(self.panel and not self.full)
        self.outer.setContentsMargins(*([0 if self.full else 16] * 4))
        g = CameraGrid(self.board)
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(0)
        cams = [self.full] if self.full else list(self.cams.values())
        cols = math.ceil(math.sqrt(len(cams)))
        self.tiles = []
        for i, c in enumerate(cams):
            tile = Tile(self, c)
            left = i % cols == 0
            right = i % cols == cols - 1 or i == len(cams) - 1
            top = i < cols
            bottom = i + cols >= len(cams)
            tile.corners = (
                left and top,
                right and top,
                left and bottom,
                right and bottom,
            )
            tile.set_full(bool(self.full))
            g.addWidget(tile, i // cols, i % cols)
            self.tiles.append(tile)
        if not cams:
            self.board.setObjectName("empty")
            g.addWidget(
                button(
                    "plus",
                    "Adicionar câmera",
                    lambda: self.open_dialog(CameraDialog(self)),
                    "Adicionar câmera",
                    "primary",
                ),
                0,
                0,
                Qt.AlignCenter,
            )
        self.update_frames()

    def update_frames(self):
        n = sum(c.frame is not None for c in self.cams.values())
        self.count.setText(f"{n} de {len(self.cams)} online")
        for tile in self.tiles:
            tile.update_frame()
        grid = self.board.layout()
        ratios = {
            round(t.image.width() / t.image.height(), 2) for t in self.tiles if t.image
        }
        ratio = (
            sum(ratios) / len(ratios)
            if ratios and max(ratios) - min(ratios) < 0.03
            else None
        )
        if grid.ratio != ratio:
            grid.ratio = ratio
            grid.invalidate()
            grid.activate()

    def store_camera(self, id, name, changed):
        if id in self.cams:
            self.cams[id].running = False
        self.h.db.execute("REPLACE INTO cams VALUES(?,?)", (id, name))
        if changed:
            self.h.set_area(id, None)
        cam = Camera(id, name, self.h.area(id))
        self.cams[id] = cam
        if self.full:
            self.full = cam
        self.grid()

    def remove_camera(self, cam):
        cam.running = False
        self.h.db.execute("DELETE FROM cams WHERE id=?", (cam.id,))
        self.h.set_area(cam.id, None)
        del self.cams[cam.id]
        if self.full:
            self.toggle_full(cam)
        else:
            self.grid()

    def rename(self, cam):
        n, ok = QInputDialog.getText(self, "Renomear câmera", "Nome", text=cam.name)
        if ok and n.strip():
            cam.name = n.strip()
            self.h.db.execute("UPDATE cams SET name=? WHERE id=?", (cam.name, cam.id))
            self.grid()

    def camera_menu(self, cam, pos=None):
        menu = QMenu(self)
        menu.addAction(
            "Voltar à grade" if self.full else "Tela cheia",
            lambda: self.toggle_full(cam),
        )
        menu.addAction("Zoom e área de leitura", lambda: self.edit_area(cam))
        if cam.area:
            menu.addAction("Remover zoom", lambda: self.set_area(cam, None))
        menu.addSeparator()
        menu.addAction("Renomear", lambda: self.rename(cam))
        menu.addAction(
            "Configurar câmera", lambda: self.open_dialog(CameraDialog(self, cam))
        )
        menu.exec(pos or QCursor.pos())
        menu.deleteLater()

    def set_area(self, cam, area):
        self.h.set_area(cam.id, area)
        cam.area = area

    def edit_area(self, cam):
        f = cam.frame
        if not f:
            return self.notify("Aguarde o sinal da câmera.")
        d = AreaDialog(self, cam, f[1])
        if d.exec():
            self.set_area(cam, d.view.area)
        d.deleteLater()

    def reset(self):
        self.page = 0
        i = self.when.currentIndex()
        self.date.setVisible(i in (2, 3))
        self.date.setDisplayFormat("MM/yyyy" if i == 3 else "dd/MM/yyyy")
        day = (self.today if i < 2 else self.date.date()).toString("yyyy-MM-dd")
        self.period = [day, day[:7], day, day[:7], ""][i]
        self.refresh()

    def flip(self, n):
        self.page += n
        self.refresh()
        self.list.scrollToTop()

    def record(self):
        item = self.list.currentItem()
        return item.data(Qt.UserRole) if item else None

    def refresh(self):
        old = self.record()
        term = self.search.text().strip()
        total = self.h.counts(term, self.period)
        self.total.setText(str(total))
        pages = max(1, math.ceil(total / 100))
        self.page = min(self.page, pages - 1)
        self.nav.setVisible(pages > 1)
        self.pages.setText(f"{self.page+1} / {pages}")
        self.prev.setEnabled(self.page > 0)
        self.next.setEnabled(self.page + 1 < pages)
        scroll = self.list.verticalScrollBar().value()
        self.list.blockSignals(True)
        self.list.clear()
        selected = 0
        for i, data in enumerate(self.h.rows(term, 100, self.period, self.page * 100)):
            item = QListWidgetItem()
            item.setData(Qt.UserRole, data)
            self.list.addItem(item)
            if old and old[0] == data[0]:
                selected = i
        self.list.setCurrentRow(selected)
        self.list.blockSignals(False)
        if scroll:
            self.list.verticalScrollBar().setValue(scroll)
        self.details()

    def details(self):
        row = self.record()
        suffix = " · " + row[3] if row else ""
        self.owner_btn.setText("Proprietário" + suffix)
        self.fipe.setText("Veículo e FIPE" + suffix)
        self.view_photo.setVisible(bool(row and self.h.has_photo(row[0])))
        self.owner_btn.setEnabled(bool(row))
        self.fipe.setEnabled(bool(row))
        self.detail.setText(
            (
                row[1].strftime("%d/%m/%Y  %H:%M:%S")
                + "  ·  "
                + row[2]
                + "\n"
                + " · ".join(filter(None, row[6:]))
            ).strip()
            if row
            else "Nenhuma passagem no período."
        )

    def owner(self):
        row = self.record()
        name, ok = QInputDialog.getText(self, row[3], "Proprietário", text=row[5])
        if ok:
            self.h.owner(row[3], name.strip())
            self.refresh()

    def vehicle(self):
        self.open_dialog(VehicleDialog(self, self.record()))

    def forget_token(self):
        if confirm(self, "API Placas", "Excluir a chave manual deste computador?"):
            try:
                keyring.delete_password("PlacaMaster", "api-placas")
            except keyring.errors.PasswordDeleteError:
                pass
            except Exception:
                self.notify("Falha ao excluir a chave.")

    def change_theme(self, light):
        self.prefs.setValue("light", light)
        self.prefs.sync()
        apply_theme(QApplication.instance(), light)
        self.refresh_icons()
        self.list.viewport().update()
        for tile in self.tiles:
            tile.update()

    def refresh_icons(self):
        accent = "#087662" if self.light.isChecked() else MINT
        self.logo.setPixmap(icon("video", accent).pixmap(26, 26))
        self.settings.setIcon(icon("settings", accent if self.release else None))
        for action, name in [
            (self.alert, "bell" if self.alerts else "bell-off"),
            (self.side, "panel-right-close" if self.panel else "panel-right-open"),
            (self.prev, "chevron-left"),
            (self.next, "chevron-right"),
            (self.search_icon, "search"),
            (self.view_photo, "eye"),
            (self.watch_action, "bell"),
            (self.up, "refresh-cw"),
            (self.excel, "download"),
            (self.owner_btn, "user-round"),
            (self.fipe, "car"),
        ]:
            action.setIcon(icon(name))

    def show_settings(self):
        anchor = self.settings.rect().bottomRight()
        anchor.setX(anchor.x() - self.options.sizeHint().width())
        anchor.setY(anchor.y() + 8)
        self.options.popup(self.settings.mapToGlobal(anchor))

    def export(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Exportar Excel", "Passagens.xlsx", "Excel (*.xlsx)"
        )
        if not path:
            return
        term, period = self.search.text().strip(), self.period

        def run():
            hist = History(DB)
            try:
                hist.export(path, term, period)
                self.q.put(("notice", "Excel salvo."))
            except Exception:
                self.q.put(("notice", "Falha ao salvar a planilha."))
            finally:
                hist.db.close()

        start(run)

    def periodic_check(self):
        if not self.alive:
            return
        if self.up.isEnabled():
            self.check_update(True)
        QTimer.singleShot(86400000, self.periodic_check)

    def check_update(self, quiet=False):
        self.up.setEnabled(False)
        self.up.setText("Verificando…")

        def run():
            try:
                self.q.put(("release", (updater.latest(), quiet)))
            except Exception:
                self.q.put(("release", (False, quiet)))

        start(run)

    def offer(self, r, quiet):
        self.up.setEnabled(True)
        self.up.setText(
            "Atualizar para " + r["version"] if r else "Verificar atualizações"
        )
        self.release = r
        self.refresh_icons()
        self.settings.setToolTip(
            "Configurações · Atualização disponível" if r else "Configurações"
        )
        if quiet and r:
            self.notify("Atualização disponível em Configurações")
        if quiet:
            return
        if not r:
            return self.notify(
                "Falha ao verificar atualização."
                if r is False
                else "Versão atualizada."
            )
        if not confirm(
            self,
            "Atualização",
            f"Versão {updater.VERSION} → {r['version']} ({r['size']/1e6:.0f} MB)\n\n{r['notes']}\n\nBaixar e abrir o instalador? O monitoramento será interrompido até reabrir o programa.",
        ):
            return
        self.up.setEnabled(False)
        self.up.setText("Baixando atualização…")

        def run():
            try:
                path = updater.download(
                    r, ROOT / "updates", lambda n: self.q.put(("progress", n))
                )
            except Exception:
                path = None
            self.q.put(("install", path))

        start(run)

    def tick(self):
        if self.today != QDate.currentDate():
            self.today = QDate.currentDate()
            self.h.prune(self.expire_photo)
            self.reset()
        self.update_frames()
        while not self.q.empty() and self.alive:
            kind, v = self.q.get()
            if kind == "detected":
                self.refresh()
                self.passage(*v)
            elif kind == "photo_error":
                QTimer.singleShot(
                    9200, lambda text=v: self.notify(text) if self.alive else None
                )
            elif kind == "telegram_error":
                self.alert.setToolTip(v)
                self.alert.setIcon(icon("bell", "#e38b35"))
                if time.monotonic() >= self.priority_until:
                    self.notify(v)
                else:
                    QTimer.singleShot(
                        9200, lambda text=v: self.notify(text) if self.alive else None
                    )
            elif kind == "refresh":
                self.refresh()
            elif kind == "status":
                self.status.setText(v)
            elif kind == "release":
                self.offer(*v)
            elif kind == "progress":
                self.up.setText(f"Baixando atualização · {v}%")
            elif kind == "install":
                try:
                    if not v:
                        raise OSError()
                    if sys.platform == "darwin":
                        subprocess.run(["/usr/bin/open", str(v)], check=True)
                    else:
                        subprocess.Popen([str(v)])
                except OSError:
                    self.up.setEnabled(True)
                    self.up.setText("Tentar atualizar novamente")
                    self.notify("Falha ao baixar, verificar ou abrir o instalador.")
                else:
                    self.close()
            elif "\n" in v:
                QMessageBox.information(self, "Veículo", v)
            else:
                self.notify(v)

    def closeEvent(self, event):
        self.alive = False
        try:
            self.outbox.put_nowait(None)
        except queue.Full:
            pass
        self.timer.stop()
        for cam in self.cams.values():
            cam.running = False
        self.h.db.close()
        event.accept()

    def confirmed(self, hist, c, frame, area, result, plate, score):
        stamp, image = frame
        camera = c.name
        event = hist.add(stamp, camera, plate, score)
        photo = None
        sending = self.telegram_enabled and self.send_photo
        error = None
        if plate in self.watch and (self.save_photo or sending):
            try:
                photo = alerts.snapshot(
                    image, area, result.detection.bounding_box, self.highlight
                )
                if self.save_photo:
                    hist.save_photo(event, photo)
            except Exception:
                error = "Falha ao salvar a foto." if photo else "Falha ao gerar a foto."
        self.q.put(
            ("detected", (plate, camera, stamp, photo if sending else None, score))
        )
        if error:
            self.q.put(("photo_error", error))

    def analyze(self):
        hist = History(DB)
        last = {}
        visits = Visits()
        visits.active = {
            p: datetime.fromisoformat(t)
            for p, t in hist.db.execute(
                "SELECT plate,max(stamp) FROM events WHERE stamp>=datetime('now','localtime','-5 minutes') GROUP BY plate"
            )
        }
        while self.alive:
            try:
                from fast_alpr import ALPR

                model = ALPR()
                break
            except Exception:
                self.q.put(("status", "IA indisponível • nova tentativa em 60 s"))
                time.sleep(60)
        self.q.put(("status", ""))
        while self.alive:
            for c in list(self.cams.values()):
                f = c.frame
                if not f or last.get(c) == f[0]:
                    continue
                last[c] = f[0]
                try:
                    area = c.area
                    for result in model.predict(zoom.crop(f[1], area)):
                        if c.area != area:
                            break
                        pair = read_plate(result.ocr)
                        if not pair or not c.running:
                            continue
                        p, s = pair
                        if not visits.accept((c.id, area), f[0], p):
                            continue
                        self.confirmed(hist, c, f, area, result, p, s)
                        token = os.getenv("PLACAFIPE_BR_TOKEN") or os.getenv(
                            "API_PLACAS_TOKEN"
                        )
                        if token and not hist.vehicle(p):
                            self.jobs.put((p, token, False))
                    self.q.put(("status", ""))
                except Exception:
                    self.q.put(("status", "Erro de leitura ou gravação"))
                    time.sleep(1)
            time.sleep(0.06)
            visits.expire(datetime.now())

    def enrich(self):
        history = History(DB)
        failed = {}
        while True:
            p, token, manual, *ids = self.jobs.get()
            try:
                month = datetime.now().strftime("%Y-%m")
                previous = history.vehicle(p)
                if previous and not manual:
                    continue
                elif not manual and failed.get(p, 0) > time.monotonic():
                    continue
                else:
                    cached = history.db.execute(
                        "SELECT info FROM quotes WHERE plate=? AND month=?",
                        (p, month),
                    ).fetchone()
                    if cached and json.loads(cached[0])[5]:
                        info = json.loads(cached[0])
                    else:
                        fetch = (
                            lookup_placafipe
                            if os.getenv("PLACAFIPE_BR_TOKEN")
                            else lookup
                        )
                        info = fetch(p, token)
                    if not any(info):
                        raise ValueError()
                    if previous:
                        info = [new or old for new, old in zip(info, previous)]
                    history.save_vehicle(p, info, month, int(ids[0]) if ids else None)
                self.q.put(("refresh", ""))
                if manual:
                    self.q.put(
                        (
                            "notice",
                            p
                            + "\n"
                            + "\n".join(
                                k + "   " + (v or "—") for k, v in zip(FIELDS, info)
                            ),
                        )
                    )
            except Exception:
                failed[p] = time.monotonic() + 3600
                self.q.put(
                    (
                        "notice" if manual else "api",
                        "Consulta indisponível para "
                        + p
                        + ". Verifique a chave e o saldo.",
                    )
                )


if __name__ == "__main__":
    QLocale.setDefault(QLocale(QLocale.Portuguese, QLocale.Brazil))
    qt = QApplication([])
    configure(qt)
    if "--test" in sys.argv:
        import numpy as np
        from fast_alpr import ALPR

        model = ALPR()
        model.predict(np.zeros((480, 640, 3), dtype=np.uint8))
        if "--sample" in sys.argv:
            sample = sys.argv[sys.argv.index("--sample") + 1]
            assert any(hit.ocr and hit.ocr.text for hit in model.predict(sample))
        if sys.platform == "darwin":
            import platform

            assert platform.machine() == "arm64"
            assert cv2.videoio_registry.hasBackend(cv2.CAP_FFMPEG)
            import AVFoundation as av

            assert av.AVCaptureDevice
        else:
            from cv2_enumerate_cameras import enumerate_cameras

            assert callable(enumerate_cameras)

        assert keyring.get_keyring().priority > 0
        import tempfile

        with tempfile.TemporaryDirectory() as d:
            ROOT = Path(d)
            DB = ROOT / "test.db"
            start = lambda *a: None
            ui = App(False)
            ui.cams = {i: Camera(i, str(i)) for i in range(12)}
            for cam in ui.cams.values():
                cam.frame = (datetime.now(), np.zeros((90, 160, 3), dtype=np.uint8))
            for plate in ("ABC1234", "ABC1D23"):
                ui.h.add(datetime.now(), "Entrada", plate, 0.98)
            ui.refresh()
            ui.grid()
            ui.show()
            qt.processEvents()
            ui.tick()
            assert ui.list.count() == 2 and len(ui.tiles) == 12
            ui.toggle_panel()
            assert ui.sidebar.isHidden()
            ui.toggle_panel()
            cam = ui.cams[0]
            ui.toggle_full(cam)
            qt.processEvents()
            assert ui.sidebar.isHidden() and len(ui.tiles) == 1
            ui.toggle_full(cam)
            qt.processEvents()
            assert ui.sidebar.isVisible()
            ui.set_area(cam, (0.1, 0.1, 0.8, 0.8))
            assert ui.h.area(0)
            ui.tick()
            ui.set_area(cam, None)
            assert ui.h.area(0) is None
            ui.close()
    else:
        ui = App()
        ui.show()
        sys.exit(qt.exec())

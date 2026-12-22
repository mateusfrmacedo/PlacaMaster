from PySide6.QtCore import Qt, QTimer, QRectF, QRect, QSize, QPointF
from PySide6.QtGui import QPainter, QPainterPath, QColor, QFont, QLinearGradient, QPen
from PySide6.QtWidgets import (
    QWidget,
    QSizePolicy,
    QFrame,
    QStyledItemDelegate,
    QStyle,
    QDialog,
)
from theme import (
    button,
    icon,
    label,
    layout,
    fade,
    pixframe,
    FG,
    MINT,
    MUTED,
    light_theme,
)
from badges import badge
import zoom


def font(size, bold=False):
    f = QFont()
    f.setPixelSize(size)
    f.setWeight(QFont.DemiBold if bold else QFont.Normal)
    return f


def fit(rect, w, h):
    scale = min(rect.width() / w, rect.height() / h)
    result = QRectF(0, 0, w * scale, h * scale)
    result.moveCenter(QRectF(rect).center())
    return result


class Tile(QWidget):
    def __init__(self, host, cam):
        super().__init__()
        self.host, self.cam = host, cam
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.image = None
        self.key = None
        self.tools = QFrame(self)
        self.tools.setObjectName("glass")
        line = layout(self.tools, pad=3, gap=1)
        for name, tip, action in [
            ("scan", "Zoom e área de leitura", lambda: host.edit_area(cam)),
            ("maximize", "Tela cheia", lambda: host.toggle_full(cam)),
            ("ellipsis", "Opções da câmera", lambda: host.camera_menu(cam)),
        ]:
            b = button(name, tip, action, kind="float")
            line.addWidget(b)
            if name == "maximize":
                self.expand = b
        self.tools.adjustSize()
        self.tools.hide()
        self.delay = QTimer(self, singleShot=True, interval=2150)
        self.delay.timeout.connect(self.conceal)
        self.full = False
        self.corners = (True, True, True, True)
        self.hover = False

    def set_full(self, active):
        self.full = active
        self.expand.setIcon(icon("minimize" if active else "maximize", FG))
        self.expand.setToolTip("Voltar à grade (Esc)" if active else "Tela cheia")
        self.reveal()
        self.update()

    def update_frame(self):
        f = self.cam.frame
        key = (f[0] if f else None, self.cam.area, self.cam.state, self.cam.name)
        if key == self.key:
            return
        self.key = key
        self.image = pixframe(zoom.crop(f[1], self.cam.area)) if f else None
        self.update()

    def resizeEvent(self, event):
        self.tools.move(max(0, self.width() - self.tools.width() - 12), 12)

    def reveal(self):
        if not self.hover:
            self.hover = True
            self.tools.show()
            fade(self.tools, 1)
            self.update()
        self.delay.start()

    def conceal(self):
        if self.tools.underMouse():
            self.delay.start()
            return
        self.hover = False
        fade(self.tools, 0)
        self.update()

    def enterEvent(self, e):
        self.reveal()

    def mouseMoveEvent(self, e):
        self.reveal()

    def leaveEvent(self, e):
        self.conceal()

    def contextMenuEvent(self, e):
        self.host.camera_menu(self.cam, e.globalPos())

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.host.toggle_full(self.cam)

    def mousePressEvent(self, e):
        if (
            not self.full
            and e.button() == Qt.LeftButton
            and e.position().y() < 52
            and e.position().x() < min(self.width() - 135, 175)
        ):
            self.host.rename(self.cam)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        if not self.full and any(self.corners):
            radius = min(19, self.width() / 2, self.height() / 2)
            clip = QPainterPath()
            clip.setFillRule(Qt.WindingFill)
            clip.addRoundedRect(QRectF(self.rect()), radius, radius)
            # Keep shared edges flush, including an incomplete last row.
            right, bottom = self.width() - radius, self.height() - radius
            for rounded, (x, y) in zip(
                self.corners, ((0, 0), (right, 0), (0, bottom), (right, bottom))
            ):
                if not rounded:
                    clip.addRect(x, y, radius, radius)
            p.setClipPath(clip)
        p.fillRect(
            self.rect(),
            QColor(
                "#05080d" if self.image else "#d3dbe0" if light_theme() else "#151f2c"
            ),
        )
        if self.image:
            target = fit(self.rect(), self.image.width(), self.image.height())
            p.drawImage(target, self.image)
        else:
            x, y = self.width() // 2, self.height() // 2
            if self.height() > 106:
                icon("video-off", "#546574" if light_theme() else MUTED).paint(
                    p, x - 14, y - 29, 28, 28
                )
            p.setFont(font(13))
            p.setPen(QColor("#546574" if light_theme() else MUTED))
            p.drawText(
                QRect(0, y + 4, self.width(), 25), Qt.AlignCenter, self.cam.state
            )
        if not self.full or self.hover:
            gradient = QLinearGradient(0, 0, 0, 83)
            gradient.setColorAt(0, QColor(0, 7, 14, 115))
            gradient.setColorAt(1, QColor(0, 7, 14, 0))
            p.fillRect(0, 0, self.width(), 83, gradient)
            p.setFont(font(13, True))
            maxw = self.width() - (175 if self.hover else 58)
            text = p.fontMetrics().elidedText(
                self.cam.name, Qt.ElideRight, max(0, maxw)
            )
            if text:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(8, 16, 26, 192))
                p.drawRoundedRect(
                    QRectF(12, 13, p.fontMetrics().horizontalAdvance(text) + 39, 30),
                    15,
                    15,
                )
                p.setBrush(QColor(MINT if self.image else "#f8b267"))
                p.drawEllipse(QPointF(27, 28), 4, 4)
                p.setPen(QColor("white"))
                p.drawText(38, 33, text)
            if self.cam.area:
                p.setPen(QColor(MINT))
                p.setBrush(QColor(8, 16, 26, 209))
                p.drawRoundedRect(QRectF(12, self.height() - 38, 66, 26), 12, 12)
                p.drawText(
                    QRect(12, self.height() - 38, 66, 26), Qt.AlignCenter, "Zoom"
                )
        p.end()


class Passage(QStyledItemDelegate):
    def sizeHint(self, opt, idx):
        return QSize(300, 82)

    def paint(self, p, opt, idx):
        _, t, cam, plate, score, name, *info = idx.data(Qt.UserRole)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        rect = opt.rect.adjusted(1, 2, -4, -5)
        active = opt.state & QStyle.State_Selected
        bg = (
            "#1b393b"
            if active
            else "#263547" if opt.state & QStyle.State_MouseOver else "#1c2735"
        )
        fg, accent, border = FG, MINT, "#243242"
        if light_theme():
            fg, accent, border = "#20313b", "#086752", "#d6dfe4"
            bg = (
                "#d9f0e9"
                if active
                else "#e8eef1" if opt.state & QStyle.State_MouseOver else "#ffffff"
            )
        p.setBrush(QColor(bg))
        p.setPen(QPen(QColor("#388877" if active else border), 1))
        p.drawRoundedRect(rect, 13, 13)
        p.translate(rect.topLeft())
        p.drawImage(QRectF(13, 19, 111, 37), badge(plate))
        x = 138
        width = rect.width() - x - 12
        p.setFont(font(13, True))
        p.setPen(QColor(fg))
        p.drawText(
            x, 30, p.fontMetrics().elidedText(name or cam, Qt.ElideRight, width - 61)
        )
        p.setPen(QColor(accent if active else fg))
        p.drawText(
            QRect(x, 13, width, 24),
            Qt.AlignRight | Qt.AlignVCenter,
            t.strftime("%H:%M"),
        )
        p.setPen(QColor("#546574" if light_theme() else MUTED))
        p.setFont(font(12))
        second = cam if name else info[0] or t.strftime("%d/%m/%Y")
        p.drawText(x, 52, p.fontMetrics().elidedText(second, Qt.ElideRight, width - 56))
        p.drawText(
            QRect(x, 35, width, 24), Qt.AlignRight | Qt.AlignVCenter, f"{score:.1%}"
        )
        p.restore()


class Selection(QWidget):
    def __init__(self, frame, area, dialog):
        super().__init__()
        self.image = pixframe(frame)
        self.dialog = dialog
        self.area = area
        self.origin = None
        self.setCursor(Qt.CrossCursor)
        self.setMinimumSize(320, 180)

    def target(self):
        return fit(self.rect(), self.image.width(), self.image.height()).toRect()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.target().contains(e.pos()):
            self.origin = e.pos() - self.target().topLeft()

    def mouseMoveEvent(self, e):
        if self.origin is None:
            return
        rect = self.target()
        end = e.pos() - rect.topLeft()
        value = zoom.selection(
            self.origin.toTuple(), end.toTuple(), rect.width(), rect.height()
        )
        if value:
            self.area = value
            self.dialog.update_text()
            self.update()

    def mouseReleaseEvent(self, e):
        self.mouseMoveEvent(e)
        self.origin = None

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        rect = self.target()
        p.drawImage(rect, self.image)
        if self.area:
            x, y, r, b = zoom.bounds(self.area, rect.width(), rect.height())
            focus = QRect(rect.x() + x, rect.y() + y, r - x, b - y)
            path = QPainterPath()
            path.addRect(QRectF(rect))
            path.addRect(QRectF(focus))
            p.fillPath(path, QColor(3, 10, 18, 165))
            p.setPen(QPen(QColor(MINT), 2))
            p.drawRect(focus.adjusted(1, 1, -1, -1))
        p.end()


class AreaDialog(QDialog):
    def __init__(self, parent, cam, frame):
        super().__init__(parent)
        self.setWindowTitle("Área de leitura · " + cam.name)
        box = layout(self, vertical=True, pad=20, gap=14)
        box.addWidget(label("Arraste para marcar onde as placas passam", "strong"))
        self.view = Selection(frame, cam.area, self)
        box.addWidget(self.view, 1)
        bar = layout()
        self.info = label("", "quiet")
        self.update_text()
        bar.addWidget(self.info)
        bar.addStretch()
        bar.addWidget(
            button(None, "Restaurar imagem inteira", self.reset, "Imagem inteira")
        )
        bar.addWidget(button(None, "Cancelar", self.reject, "Cancelar"))
        bar.addWidget(
            button(
                "check", "Aplicar área de leitura", self.accept, "Aplicar", "primary"
            )
        )
        box.addLayout(bar)
        screen = self.screen().availableGeometry()
        self.resize(min(1000, screen.width() - 80), min(660, screen.height() - 90))

    def update_text(self):
        im = self.view.image
        x, y, r, b = zoom.bounds(self.view.area, im.width(), im.height())
        self.info.setText(f"{r-x} × {b-y} px")

    def reset(self):
        self.view.area = None
        self.view.update()
        self.update_text()

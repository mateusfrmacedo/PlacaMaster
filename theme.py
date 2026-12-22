"""Interface comum do monitor e das janelas de configuração."""
import sys

from functools import lru_cache
from pathlib import Path
from PySide6.QtCore import Qt, QSize, QRectF
from PySide6.QtGui import QIcon, QPixmap, QPainter, QImage, QColor
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QPushButton,
    QLabel,
    QHBoxLayout,
    QVBoxLayout,
    QFrame,
    QApplication,
    QStyleFactory,
)

ASSETS = Path(__file__).parent / "assets"
MINT = "#54e0bd"
FG = "#eaf0f6"
MUTED = "#95a5b7"
BASE = "#0c1119"


def light_theme():
    return bool(QApplication.instance().property("lightTheme"))


def icon(name, color=None):
    return render_icon(name, color or ("#293945" if light_theme() else FG))


@lru_cache(maxsize=80)
def render_icon(name, color):
    svg = (
        (ASSETS / "icons" / (name + ".svg")).read_text().replace("currentColor", color)
    )
    pix = QPixmap(64, 64)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    pix.setDevicePixelRatio(3)
    return QIcon(pix)


def button(name, tip, action, text="", kind="tool"):
    b = QPushButton(text)
    if name:
        b.setIcon(
            icon(
                name,
                "#092e2a" if kind == "primary" else FG if kind == "float" else None,
            )
        )
    b.setIconSize(QSize(18, 18))
    b.setObjectName(kind)
    b.setCursor(Qt.PointingHandCursor)
    b.setAccessibleName(tip)
    b.setToolTip(tip)
    b.setAutoDefault(False)
    b.clicked.connect(action)
    if not text:
        b.setFixedSize(36, 36)
    return b


def label(text, style=""):
    l = QLabel(text)
    l.setTextFormat(Qt.PlainText)
    if style:
        l.setObjectName(style)
    return l


def layout(parent=None, *, vertical=False, pad=0, gap=8):
    l = (QVBoxLayout if vertical else QHBoxLayout)(parent)
    l.setContentsMargins(pad, pad, pad, pad)
    l.setSpacing(gap)
    return l


def pixframe(array):
    h, w = array.shape[:2]
    # QImage needs contiguous storage for cropped views.
    if not array.flags.c_contiguous:
        array = array.copy()
    return QImage(array.data, w, h, array.strides[0], QImage.Format_BGR888).copy()


def fade(widget, opacity, duration=165):
    from PySide6.QtCore import QPropertyAnimation, QEasingCurve
    from PySide6.QtWidgets import QGraphicsOpacityEffect

    if not hasattr(widget, "animation"):
        effect = QGraphicsOpacityEffect(widget)
        effect.setOpacity(0)
        widget.setGraphicsEffect(effect)
        widget.animation = QPropertyAnimation(effect, b"opacity", widget)
        widget.animation.setEasingCurve(QEasingCurve.OutCubic)
    a = widget.animation
    a.stop()
    a.setDuration(duration)
    a.setStartValue(widget.graphicsEffect().opacity())
    a.setEndValue(opacity)
    widget.setAttribute(Qt.WA_TransparentForMouseEvents, opacity == 0)
    a.start()


def configure(app):
    app.setStyle("Fusion")
    if sys.platform != "darwin":
        app.setWindowIcon(QIcon(str(ASSETS / "PlacaMaster.png")))
    apply_theme(app, False)


def apply_theme(app, light):
    app.setProperty("lightTheme", light)
    base = """
    QWidget {color:#edf2f8;font-size:14px;selection-background-color:#226356;}
    QWidget#monitor,QDialog,QMessageBox,QInputDialog {background:#0c1119;}
    QLabel {background:transparent;}
    QPlainTextEdit {background:#0e151f;border:1px solid #283747;border-radius:12px;padding:8px;}
    QFrame#panel,QFrame#empty {background:#141c27;border-radius:19px;}
    QFrame#glass {background:rgba(10,17,27,202);border:1px solid rgba(255,255,255,42);border-radius:16px;}
    QFrame#toast {background:#182a31;border:1px solid #439984;border-radius:16px;}
    QLabel#heading {font-size:21px;font-weight:650;letter-spacing:-0.4px;}
    QLabel#strong {font-size:15px;font-weight:600;}
    QLabel#quiet {color:#9aabbf;font-size:13px;}
    QLabel#warning {color:#ffc180;font-size:13px;}
    QLabel#pill {color:#63e7c7;background:#173934;border-radius:11px;padding:3px 9px;font-weight:600;}
    QLabel#date {color:#64e3c5;font-size:13px;font-weight:600;}
    QPushButton,QComboBox,QDateEdit,QLineEdit {background:#202c3b;border:1px solid transparent;border-radius:12px;padding:8px 13px;min-height:19px;font-weight:500;}
    QPushButton#tool {background:#192431;padding:0;}
    QPushButton#float {background:transparent;padding:0;border-radius:11px;}
    QPushButton:hover,QPushButton#tool:hover,QPushButton#float:hover,QComboBox:hover {background:#304257;}
    QPushButton:pressed,QPushButton#float:pressed {background:#3e596e;}
    QPushButton#primary {background:#54e0bd;color:#092e2a;font-weight:650;}
    QPushButton#primary:hover {background:#88efd7;}
    QPushButton#danger {color:#ffa69e;background:#39232b;}
    QPushButton:disabled {color:#6d8093;background:#17212e;}
    QLineEdit {background:#0e151f;border-color:#283747;font-weight:400;}
    QLineEdit:focus,QPushButton:focus,QComboBox:focus {border-color:#54e0bd;}
    QComboBox::drop-down {border:none;width:24px;}
    QComboBox {padding-right:23px;}
    QMenu,QComboBox QAbstractItemView,QCalendarWidget QWidget {background:#182331;color:#edf2f8;border:1px solid #2b3a4a;padding:5px;}
    QMenu::item {padding:9px 18px;border-radius:7px;}
    QMenu::item:selected {background:#2b4054;}
    QMenu::separator {height:1px;background:#324355;margin:5px;}
    QListWidget {border:0;background:transparent;outline:0;}
    QScrollBar:vertical {width:6px;background:transparent;}
    QScrollBar::handle:vertical {background:#394958;border-radius:3px;min-height:24px;}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
    QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent;}
    QToolTip {background:#233243;color:#edf2f8;padding:5px;border:0;}
    """
    gray = """
    QWidget {color:#20313b;selection-background-color:#167362;selection-color:white;}
    QWidget#monitor,QDialog,QMessageBox,QInputDialog {background:#e2e5e8;}
    QFrame#panel,QFrame#empty {background:#f3f5f6;}
    QFrame#toast {background:#e0f4eb;border-color:#439984;}
    QPlainTextEdit {background:#fafbfc;border-color:#cdd4d9;}
    QLabel#quiet {color:#50616e;}
    QLabel#warning {color:#904107;}
    QLabel#pill {color:#086752;background:#cfebe3;}
    QLabel#date {color:#086752;}
    QPushButton,QComboBox,QDateEdit,QLineEdit,QPushButton#tool {background:#fafbfc;border-color:#cdd4d9;}
    QPushButton:hover,QPushButton#tool:hover,QComboBox:hover {background:#d6dfe4;}
    QPushButton:pressed {background:#c6d1d9;}
    QPushButton#primary {background:#45d9b6;border-color:transparent;}
    QPushButton#danger {background:#ffe4e4;color:#962639;}
    QPushButton:disabled,QMenu::item:disabled {background:transparent;color:#657380;}
    QLineEdit:focus,QPushButton:focus,QComboBox:focus {border-color:#168873;}
    QMenu,QComboBox QAbstractItemView,QCalendarWidget QWidget {background:#f8fafb;color:#20313b;border-color:#cbd5da;}
    QMenu::item:selected,QComboBox QAbstractItemView::item:selected {background:#dbe7e9;color:#20313b;}
    QMenu::separator {background:#d2dade;}
    QScrollBar::handle:vertical {background:#a9b6bf;}
    QToolTip {background:#fff;color:#20313b;}
    """
    app.setStyleSheet(base + (gray if light else ""))

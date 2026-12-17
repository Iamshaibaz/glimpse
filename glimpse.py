#!/usr/bin/env python3
"""Glimpse: a small image viewer for Linux (PySide6)."""
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QAction, QImageReader, QKeySequence, QPixmap, QTransform
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QGraphicsPixmapItem, QGraphicsScene,
    QGraphicsView, QLabel, QMainWindow,
)

EXTS = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tif", ".tiff", ".svg", ".ico"}


class View(QGraphicsView):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setScene(QGraphicsScene(self))
        self.item = QGraphicsPixmapItem()
        self.item.setTransformationMode(Qt.SmoothTransformation)
        self.scene().addItem(self.item)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setBackgroundBrush(Qt.black)
        self.setFrameShape(QGraphicsView.NoFrame)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.fit = True

    def set_pixmap(self, pm):
        self.item.setPixmap(pm)
        self.item.setTransform(QTransform())
        self.scene().setSceneRect(QRectF(pm.rect()))
        self.fit_view()

    def fit_view(self):
        self.fit = True
        self.resetTransform()
        if not self.item.pixmap().isNull():
            self.fitInView(self.item, Qt.KeepAspectRatio)
        self.win.update_status()

    def actual_size(self):
        self.fit = False
        self.resetTransform()
        self.win.update_status()

    def zoom(self, factor):
        self.fit = False
        self.scale(factor, factor)
        self.win.update_status()

    def percent(self):
        return round(self.transform().m11() * 100)

    def wheelEvent(self, e):
        self.zoom(1.15 if e.angleDelta().y() > 0 else 1 / 1.15)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.fit:
            self.fit_view()

    def mouseDoubleClickEvent(self, e):
        self.win.toggle_fullscreen()


class Glimpse(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Glimpse")
        self.resize(1000, 700)
        self.setAcceptDrops(True)
        self.files, self.index, self.rotation = [], -1, 0
        self.view = View(self)
        self.setCentralWidget(self.view)
        self.status = QLabel("Open an image with Ctrl+O, or drop one here")
        self.statusBar().addWidget(self.status)
        self._actions()

    def _act(self, text, keys, fn):
        a = QAction(text, self)
        a.setShortcuts([QKeySequence(k) for k in keys])
        a.triggered.connect(fn)
        self.addAction(a)
        return a

    def _actions(self):
        f = self.menuBar().addMenu("&File")
        f.addAction(self._act("Open...", ["Ctrl+O"], self.open_dialog))
        f.addAction(self._act("Quit", ["Ctrl+Q"], self.close))
        v = self.menuBar().addMenu("&View")
        for text, keys, fn in [
            ("Next image", ["Right", "Space"], lambda: self.step(1)),
            ("Previous image", ["Left", "Backspace"], lambda: self.step(-1)),
            ("Zoom in", ["+", "="], lambda: self.view.zoom(1.25)),
            ("Zoom out", ["-"], lambda: self.view.zoom(0.8)),
            ("Fit to window", ["F"], self.view.fit_view),
            ("Actual size", ["1"], self.view.actual_size),
            ("Rotate right", ["R"], lambda: self.rotate(90)),
            ("Rotate left", ["Shift+R"], lambda: self.rotate(-90)),
            ("Fullscreen", ["F11"], self.toggle_fullscreen),
        ]:
            v.addAction(self._act(text, keys, fn))

    def open_dialog(self):
        exts = " ".join("*" + e for e in sorted(EXTS))
        path, _ = QFileDialog.getOpenFileName(self, "Open image", "", f"Images ({exts})")
        if path:
            self.open_path(Path(path))

    def open_path(self, path):
        path = path.resolve()
        folder = path.parent
        self.files = sorted(
            (p for p in folder.iterdir() if p.suffix.lower() in EXTS),
            key=lambda p: p.name.lower(),
        )
        self.index = self.files.index(path) if path in self.files else -1
        if self.index < 0:
            self.files, self.index = [path], 0
        self.show_current()

    def show_current(self):
        path = self.files[self.index]
        reader = QImageReader(str(path))
        reader.setAutoTransform(True)
        img = reader.read()
        if img.isNull():
            self.status.setText(f"Cannot open {path.name}: {reader.errorString()}")
            return
        self.rotation = 0
        self.view.set_pixmap(QPixmap.fromImage(img))
        self.setWindowTitle(f"{path.name} - Glimpse")

    def step(self, d):
        if self.files:
            self.index = (self.index + d) % len(self.files)
            self.show_current()

    def rotate(self, deg):
        pm = self.view.item.pixmap()
        if pm.isNull():
            return
        self.view.set_pixmap(pm.transformed(QTransform().rotate(deg), Qt.SmoothTransformation))

    def toggle_fullscreen(self):
        full = not self.isFullScreen()
        self.setWindowState(self.windowState() ^ Qt.WindowFullScreen)
        self.menuBar().setVisible(not full)
        self.statusBar().setVisible(not full)

    def update_status(self):
        if self.index < 0:
            return
        pm = self.view.item.pixmap()
        self.status.setText(
            f"{self.files[self.index].name}   {pm.width()}x{pm.height()}   "
            f"{self.view.percent()}%   ({self.index + 1}/{len(self.files)})"
        )

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        for url in e.mimeData().urls():
            p = Path(url.toLocalFile())
            if p.is_file():
                self.open_path(p)
                break

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape and self.isFullScreen():
            self.toggle_fullscreen()
        else:
            super().keyPressEvent(e)


def main():
    app = QApplication(sys.argv)
    w = Glimpse()
    w.show()
    if len(sys.argv) > 1:
        w.open_path(Path(sys.argv[1]))
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

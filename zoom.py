"""Área de leitura em frações do quadro original, independente da grade."""

import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk, ImageEnhance
import cv2


def bounds(area, width, height):
    if area is None:
        return 0, 0, width, height
    l, t, r, b = area
    x = min(width - 1, max(0, round(l * width)))
    y = min(height - 1, max(0, round(t * height)))
    return (
        x,
        y,
        max(x + 1, min(width, round(r * width))),
        max(y + 1, min(height, round(b * height))),
    )


def crop(frame, area):
    if area is None:
        return frame
    h, w = frame.shape[:2]
    x, y, r, b = bounds(area, w, h)
    return frame[y:b, x:r]


def selection(start, end, width, height):
    x, r = sorted(min(width, max(0, p[0])) for p in (start, end))
    y, b = sorted(min(height, max(0, p[1])) for p in (start, end))
    if r - x < 12 or b - y < 12:
        return None
    return x / width, y / height, r / width, b / height


class Editor:
    def __init__(self, parent, cam, frame, save):
        self.save = save
        self.area = cam.area
        self.start = None
        self.win = win = tk.Toplevel(parent)
        win.title("Área de leitura • " + cam.name)
        win.configure(bg="#172333")
        win.transient(parent)
        win.resizable(False, False)
        win.bind("<Escape>", lambda e: win.destroy())
        self.h, self.w = frame.shape[:2]
        scale = min(
            1120 / self.w,
            (win.winfo_screenwidth() - 80) / self.w,
            (win.winfo_screenheight() - 220) / self.h,
            max(1, 640 / self.w),
        )
        size = (max(1, round(self.w * scale)), max(1, round(self.h * scale)))
        self.image = Image.fromarray(
            cv2.cvtColor(cv2.resize(frame, size), cv2.COLOR_BGR2RGB)
        )
        self.width, self.height = size
        ttk.Label(
            win,
            text="Arraste sobre a imagem para marcar onde as placas passam.",
            padding=12,
        ).pack(anchor="w")
        self.canvas = tk.Canvas(
            win,
            width=self.width,
            height=self.height,
            bg="#070d16",
            highlightthickness=0,
            cursor="crosshair",
        )
        self.canvas.pack(padx=12)
        self.canvas.bind("<ButtonPress-1>", self.begin)
        self.canvas.bind("<B1-Motion>", self.drag)
        self.canvas.bind("<ButtonRelease-1>", self.end)
        self.normal = ImageTk.PhotoImage(self.image)
        self.dim = ImageTk.PhotoImage(ImageEnhance.Brightness(self.image).enhance(0.32))
        self.label = ttk.Label(win, padding=10, foreground="#56e0bd")
        self.label.pack(anchor="w")
        bar = ttk.Frame(win, padding=(12, 0, 12, 12))
        bar.pack(fill="x")
        ttk.Button(bar, text="Imagem inteira", command=self.reset).pack(side="left")
        self.apply = ttk.Button(
            bar, text="Aplicar", style="Primary.TButton", command=self.commit
        )
        self.apply.pack(side="right")
        ttk.Button(bar, text="Cancelar", command=win.destroy).pack(side="right", padx=6)
        self.draw()
        win.grab_set()

    def draw(self):
        c = self.canvas
        c.delete("all")
        self.apply.configure(state="normal")
        c.create_image(0, 0, image=self.dim if self.area else self.normal, anchor="nw")
        if self.area:
            rect = bounds(self.area, self.width, self.height)
            self.patch = ImageTk.PhotoImage(self.image.crop(rect))
            c.create_image(*rect[:2], image=self.patch, anchor="nw")
            c.create_rectangle(*rect, outline="#56e0bd", width=2)
            x, y, r, b = bounds(self.area, self.w, self.h)
            self.label.configure(
                text=f"{r-x} × {b-y} px   •   Leitura apenas dentro da seleção"
            )
        else:
            self.label.configure(
                text=f"{self.w} × {self.h} px   •   Leitura na imagem inteira"
            )

    def begin(self, event):
        self.start = event.x, event.y

    def drag(self, event):
        if self.start is None:
            return
        area = selection(self.start, (event.x, event.y), self.width, self.height)
        if area:
            self.area = area
            self.draw()
        else:
            self.label.configure(text="Arraste um pouco mais para selecionar uma área.")
            self.apply.configure(state="disabled")

    def end(self, event):
        self.drag(event)
        self.start = None

    def reset(self):
        self.area = None
        self.draw()

    def commit(self):
        self.save(self.area)
        self.win.destroy()

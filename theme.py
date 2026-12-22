"""Controles ttk escaláveis para a grade e os diálogos."""

from PIL import Image, ImageDraw, ImageTk
import sys

BG = "#0b111b"
CARD = "#172333"
TEXT = "#eff5ff"
MINT = "#56e0bd"
FONT = "Helvetica Neue" if sys.platform == "darwin" else "Segoe UI"


def controls(root, style):
    root.skin = []

    def sprite(image, size):
        photo = ImageTk.PhotoImage(image.resize(size, Image.Resampling.LANCZOS))
        root.skin.append(photo)
        return photo

    def surface(color, outline=None):
        image = Image.new("RGBA", (128, 128))
        ImageDraw.Draw(image).rounded_rectangle(
            (0, 0, 127, 127), radius=51, fill=color, outline=outline, width=5
        )
        return sprite(image, (32, 32))

    for name, color, hover, pressed, ink, base in [
        ("TButton", "#2a3b52", "#39506b", "#1e3148", TEXT, CARD),
        ("Bar.TButton", "#1b2a3e", "#304760", "#23354b", TEXT, BG),
        ("Primary.TButton", MINT, "#87f0d5", "#35b99a", BG, CARD),
        ("Add.TButton", MINT, "#87f0d5", "#35b99a", BG, BG),
    ]:
        element = name + ".surface"
        style.element_create(
            element,
            "image",
            surface(color),
            ("disabled", surface("#223044")),
            ("pressed", surface(pressed)),
            ("active", surface(hover)),
            ("focus", surface(color, "#88bfff")),
            border=14,
            padding=0,
            sticky="nsew",
        )
        style.layout(
            name,
            [
                (
                    element,
                    {
                        "sticky": "nswe",
                        "children": [
                            (
                                "Button.padding",
                                {
                                    "sticky": "nswe",
                                    "children": [("Button.label", {"sticky": "nswe"})],
                                },
                            )
                        ],
                    },
                )
            ],
        )
        style.configure(
            name,
            padding=(16, 10),
            anchor="center",
            background=base,
            foreground=ink,
            font=(FONT, 11, "bold"),
        )
        style.map(
            name, foreground=[("disabled", "#798ba1")], background=[("active", base)]
        )
    root.option_add("*TButton.cursor", "hand2")
    style.element_create(
        "Input.surface",
        "image",
        surface("#0f1927", "#324459"),
        ("focus", surface("#0f1927", MINT)),
        border=14,
        padding=0,
        sticky="nswe",
    )
    style.layout(
        "TEntry",
        [
            (
                "Input.surface",
                {
                    "sticky": "nswe",
                    "children": [
                        (
                            "Entry.padding",
                            {
                                "sticky": "nswe",
                                "children": [("Entry.textarea", {"sticky": "nswe"})],
                            },
                        )
                    ],
                },
            )
        ],
    )
    style.configure(
        "TEntry", padding=(12, 9), insertcolor=TEXT, fieldbackground="#0f1927"
    )
    style.configure(
        "TCombobox",
        padding=6,
        arrowcolor=TEXT,
        borderwidth=0,
        lightcolor=CARD,
        darkcolor=CARD,
    )
    style.configure("Treeview", borderwidth=0, relief="flat")
    style.configure(
        "Treeview.Heading",
        relief="flat",
        borderwidth=0,
        lightcolor=CARD,
        darkcolor=CARD,
    )
    style.layout(
        "Vertical.TScrollbar",
        [
            (
                "Vertical.Scrollbar.trough",
                {
                    "sticky": "ns",
                    "children": [
                        ("Vertical.Scrollbar.thumb", {"expand": True, "sticky": "nswe"})
                    ],
                },
            )
        ],
    )
    style.configure(
        "Vertical.TScrollbar",
        background="#385069",
        troughcolor=BG,
        lightcolor="#385069",
        darkcolor="#385069",
        bordercolor=BG,
        arrowsize=9,
    )
    image = Image.new("RGBA", (96, 96))
    pen = ImageDraw.Draw(image)
    for a in (-1, 1):
        for b in (-1, 1):
            x, y = 48 + a * 31, 48 + b * 31
            pen.line(
                [(x - a * 20, y), (x, y), (x, y - b * 20)],
                fill=TEXT,
                width=9,
                joint="curve",
            )
    return sprite(image, (21, 21))

import os

os.environ["OPENCV_LOG_LEVEL"] = "SILENT"
os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp"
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
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import cv2, keyring
from PIL import Image, ImageTk
from core import History, url, read_plate, lookup, FIELDS, json, datetime

BG = "#0b111b"
CARD = "#172333"
TEXT = "#eff5ff"
MINT = "#56e0bd"
ROOT = Path(os.getenv("LOCALAPPDATA", Path.home())) / "PlacaMaster"
DB = ROOT / "placas.db"


def start(fn, *args):
    threading.Thread(target=fn, args=args, daemon=True).start()


class Camera:
    def __init__(self, id, name):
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
                cap = cv2.VideoCapture(
                    source,
                    cv2.CAP_FFMPEG,
                    [
                        cv2.CAP_PROP_OPEN_TIMEOUT_MSEC,
                        6000,
                        cv2.CAP_PROP_READ_TIMEOUT_MSEC,
                        6000,
                    ],
                )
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


class App:
    def __init__(self, r):
        self.r = r
        r.title("PlacaMaster")
        r.geometry("1360x800")
        r.minsize(930, 580)
        r.configure(bg=BG)
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            ".",
            font=("Segoe UI", 10),
            background=CARD,
            foreground=TEXT,
            fieldbackground=BG,
            bordercolor=CARD,
        )
        style.configure("TButton", padding=8, background="#263950")
        style.map("TButton", background=[("active", "#365879")])
        style.configure("Treeview", rowheight=34)
        style.configure("Treeview.Heading", background=CARD, foreground=MINT)
        style.map("Treeview", background=[("selected", "#26506a")])
        ROOT.mkdir(exist_ok=True)
        self.h = History(DB)
        self.q = queue.Queue()
        self.jobs = queue.Queue()
        self.cams = {
            i: Camera(i, n) for i, n in self.h.db.execute("SELECT * FROM cams")
        }
        self.limit = dict(self.h.db.execute("SELECT * FROM settings")).get("limit", 90)
        self.focus = None
        bar = tk.Frame(r, bg=BG)
        bar.pack(fill="x", padx=14, pady=14)
        tk.Label(
            bar, text="PlacaMaster", bg=BG, fg=MINT, font=("Segoe UI", 19, "bold")
        ).pack(side="left", padx=8)
        self.status = tk.Label(bar, text="Iniciando IA…", bg=BG, fg=TEXT)
        self.status.pack(side="left")

        def button(parent, label, fn):
            ttk.Button(parent, text=label, command=fn).pack(side="right", padx=3)

        button(bar, "+ Câmera", self.setup)
        button(bar, "Grade", lambda: self.grid(None))
        button(bar, "Excel", self.export)
        var = tk.StringVar(value=str(self.limit))
        box = ttk.Combobox(
            bar,
            textvariable=var,
            values=list(range(80, 101)),
            width=4,
            state="readonly",
        )
        box.pack(side="right", padx=6)

        def change(e):
            self.limit = int(var.get())
            with self.h.db:
                self.h.db.execute(
                    "REPLACE INTO settings VALUES('limit',?)", (self.limit,)
                )

        box.bind("<<ComboboxSelected>>", change)
        tk.Label(bar, text="Confiança mínima (%)", bg=BG, fg=TEXT).pack(side="right")
        side = ttk.Frame(r, padding=12)
        side.pack(side="right", fill="y", padx=(0, 14), pady=(0, 14))
        ttk.Label(side, text="Passagens", font=("Segoe UI", 15, "bold")).pack(
            anchor="w"
        )
        self.search = ttk.Entry(side)
        self.search.pack(fill="x", pady=7)
        self.search.bind("<KeyRelease>", lambda e: self.refresh())
        self.note = ttk.Label(side)
        self.note.pack(anchor="w")
        self.tree = ttk.Treeview(
            side,
            columns=("Placa", "Data e hora", "%", "Câmera"),
            show="headings",
            selectmode="browse",
        )
        for k, w in zip(self.tree["columns"], [83, 124, 53, 102]):
            self.tree.heading(k, text=k)
            self.tree.column(k, width=w, anchor="center")
        self.tree.pack(fill="both", expand=True, pady=8)
        self.tree.bind("<<TreeviewSelect>>", self.detail)
        self.info = ttk.Label(side, wraplength=345, justify="left")
        self.info.pack(anchor="w")
        self.wall = tk.Frame(r, bg=BG)
        self.wall.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        r.bind("<Escape>", lambda e: self.grid(None))
        self.grid(None)
        self.refresh()
        self.clean()
        start(self.analyze)
        if os.getenv("API_PLACAS_TOKEN"):
            start(self.enrich)
        self.tick()

    def clean(self):
        self.h.prune()
        self.r.after(86400000, self.clean)

    def setup(self, cam=None):
        w = tk.Toplevel(self.r)
        w.title("Câmera Intelbras")
        w.configure(bg=CARD)
        w.grab_set()
        entries = []
        for i, (name, value) in enumerate(
            zip(
                [
                    "Nome",
                    "IP ou host:porta",
                    "Usuário",
                    "Senha",
                    "Canal DVR",
                    "Fluxo (0 principal, 1 extra)",
                ],
                [cam.name if cam else "", "", "", "", "1", "0"],
            )
        ):
            ttk.Label(w, text=name).grid(row=i, column=0, padx=12, pady=8, sticky="w")
            e = ttk.Entry(w, width=30, show="*" if i == 3 else "")
            e.insert(0, value)
            e.grid(row=i, column=1, padx=12)
            entries.append(e)
        id = cam.id if cam else uuid.uuid4().hex

        def finish():
            if cam:
                cam.running = False
            self.h.db.commit()
            w.destroy()
            self.grid(None)

        def remove():
            if messagebox.askyesno(
                "Remover", f"Remover {cam.name} da grade?", parent=w
            ):
                try:
                    keyring.delete_password("PlacaMaster", id)
                except keyring.errors.PasswordDeleteError:
                    pass
                self.h.db.execute("DELETE FROM cams WHERE id=?", (id,))
                del self.cams[id]
                finish()

        def save():
            import re

            n, h, u, p, ch, s = [e.get() for e in entries]
            if not (
                n.strip()
                and re.fullmatch(r"[a-zA-Z0-9.-]+(:[0-9]{1,5})?", h)
                and u
                and p
                and ch.isdecimal()
                and int(ch) > 0
                and s in ("0", "1")
            ):
                return messagebox.showerror(
                    "Dados inválidos",
                    "Preencha todos os campos. Exemplo de IP 192.168.1.20:554",
                    parent=w,
                )
            try:
                keyring.set_password("PlacaMaster", id, url(h, u, p, ch, s))
            except Exception:
                return messagebox.showerror(
                    "Credenciais", "Falha ao salvar no cofre do sistema.", parent=w
                )
            self.h.db.execute("REPLACE INTO cams VALUES(?,?)", (id, n))
            self.cams[id] = Camera(id, n)
            finish()

        if cam:
            ttk.Button(w, text="Remover", command=remove).grid(row=6, column=0)
        ttk.Button(w, text="Salvar", command=save).grid(row=6, column=1, pady=12)

    def grid(self, focus):
        self.focus = focus
        self.r.attributes("-fullscreen", bool(focus))
        for child in self.wall.winfo_children():
            child.destroy()
        self.tiles = {}
        board = tk.Frame(self.wall, bg=BG)
        board.pack(fill="both", expand=True)
        if not self.cams:
            ttk.Button(
                board, text="+  Conectar primeira câmera", command=self.setup
            ).place(relx=0.5, rely=0.5, anchor="center")
            return
        cams = [focus] if focus else list(self.cams.values())
        cols = math.ceil(math.sqrt(len(cams)))
        for i, c in enumerate(cams):
            y, x = divmod(i, cols)
            board.rowconfigure(y, weight=1, uniform="a")
            board.columnconfigure(x, weight=1, uniform="b")
            tile = tk.Frame(board, bg=CARD)
            tile.grid(row=y, column=x, sticky="nsew", padx=4, pady=4)
            tile.pack_propagate(False)
            bar = tk.Frame(tile, bg=CARD)
            bar.pack(fill="x")
            tk.Button(bar, text="•••", command=lambda c=c: self.setup(c)).pack(
                side="right"
            )
            title = tk.Label(bar, bg=CARD, fg=MINT)
            title.pack(side="left")
            v = tk.Label(tile, bg="#05090e", fg=TEXT, cursor="hand2")
            v.pack(fill="both", expand=True)
            v.bind("<Double-Button-1>", lambda e, c=c: self.grid(None if focus else c))
            self.tiles[c] = (title, v)

    def tick(self):
        while not self.q.empty():
            k, msg = self.q.get()
            if k == "refresh":
                self.refresh()
            elif k == "api":
                self.info.config(text=msg)
            elif k == "notice":
                messagebox.showinfo("PlacaMaster", msg)
            else:
                self.status.config(text=msg)
        for c, (title, v) in self.tiles.items():
            title.config(text="  " + c.name)
            f = c.frame
            if f is None:
                v.config(image="", text=c.state)
                v.last = None
            elif getattr(v, "last", None) != f[0]:
                v.last = f[0]
                a = f[1]
                h, w = a.shape[:2]
                scale = min(v.winfo_width() / w, v.winfo_height() / h)
                a = cv2.resize(a, (max(1, int(w * scale)), max(1, int(h * scale))))
                v.photo = ImageTk.PhotoImage(
                    Image.fromarray(cv2.cvtColor(a, cv2.COLOR_BGR2RGB))
                )
                v.config(image=v.photo, text="")
        self.r.after(125, self.tick)

    def analyze(self):
        hist = History(DB)
        last = {}
        seen = {}
        while True:
            try:
                from fast_alpr import ALPR

                model = ALPR()
                break
            except Exception:
                self.q.put(("status", "IA indisponível • nova tentativa em 60 s"))
                time.sleep(60)
        self.q.put(("status", "IA ativa"))
        while True:
            for c in list(self.cams.values()):
                f = c.frame
                if not f or last.get(c) == f[0]:
                    continue
                last[c] = f[0]
                try:
                    for result in model.predict(f[1]):
                        pair = read_plate(result.ocr, self.limit)
                        if not pair or not c.running:
                            continue
                        p, s = pair
                        key = c.id, p
                        now = time.monotonic()
                        previous = seen.get(key, -100)
                        seen[key] = now
                        if now - previous < 30:
                            continue
                        hist.add(f[0], c.name, p, s)
                        self.q.put(("refresh", ""))
                        if os.getenv("API_PLACAS_TOKEN"):
                            self.jobs.put((p, f[0].strftime("%Y-%m")))
                    self.q.put(("status", "IA ativa"))
                except Exception:
                    self.q.put(("status", "Erro de leitura ou gravação"))
                    time.sleep(1)
            time.sleep(0.06)
            now = time.monotonic()
            seen = {k: v for k, v in seen.items() if now - v < 30}

    def enrich(self):
        db = History(DB).db
        failed = {}
        while True:
            p, m = self.jobs.get()
            try:
                row = db.execute(
                    "SELECT info FROM events WHERE plate=? AND stamp LIKE ? AND info IS NOT NULL LIMIT 1",
                    (p, m + "%"),
                ).fetchone()
                if not row and failed.get(p, 0) > time.monotonic():
                    continue
                info = (
                    json.loads(row[0])
                    if row
                    else lookup(p, os.environ["API_PLACAS_TOKEN"])
                )
                if not any(info):
                    raise ValueError()
                with db:
                    db.execute(
                        "UPDATE events SET info=? WHERE plate=? AND stamp LIKE ? AND info IS NULL",
                        (json.dumps(info), p, m + "%"),
                    )
                self.q.put(("refresh", ""))
            except Exception:
                failed[p] = time.monotonic() + 3600
                self.q.put(("api", "Erro na consulta de " + p))

    def term(self):
        return self.search.get().strip().upper().replace("-", "")

    def refresh(self):
        old = self.tree.focus()
        self.tree.delete(*self.tree.get_children())
        self.data = {}
        for i, t, c, p, s, *info in self.h.rows(self.term(), 500):
            self.data[str(i)] = info
            self.tree.insert(
                "",
                "end",
                iid=str(i),
                values=(p, t.strftime("%d/%m %H:%M:%S"), f"{s*100:.1f}", c),
            )
        self.note.config(
            text=f"Filtrar por placa acima  •  {len(self.data)} de até 500 recentes"
        )
        if self.data:
            key = old if old in self.data else next(iter(self.data))
            self.tree.selection_set(key)
            self.tree.focus(key)
        self.detail()

    def detail(self, *args):
        info = self.data.get(self.tree.focus(), [])
        self.info.config(
            text="  •  ".join(k + " " + v for k, v in zip(FIELDS, info) if v)
            or (
                "Sem dados veiculares"
                if os.getenv("API_PLACAS_TOKEN")
                else "Consulta veicular desativada"
            )
        )

    def export(self):
        term = self.term()
        path = filedialog.asksaveasfilename(
            defaultextension=".xlsx", initialfile="Passagens.xlsx"
        )
        if not path:
            return

        def run():
            try:
                History(DB).export(path, term)
            except Exception:
                self.q.put(
                    (
                        "notice",
                        "Não foi possível exportar. Confira o filtro e o arquivo.",
                    )
                )
            else:
                self.q.put(("notice", "Excel salvo."))

        start(run)


if __name__ == "__main__":
    r = tk.Tk()
    if "--test" in sys.argv:
        import numpy as np
        from fast_alpr import ALPR

        ALPR().predict(np.zeros((480, 640, 3), dtype=np.uint8))
        assert keyring.get_keyring().priority > 0
        import tempfile

        with tempfile.TemporaryDirectory() as d:
            ROOT = Path(d)
            DB = ROOT / "test.db"
            start = lambda *a: None
            ui = App(r)
            ui.cams = {i: Camera(i, str(i)) for i in range(12)}
            for cam in ui.cams.values():
                cam.frame = (datetime.now(), np.zeros((90, 160, 3), dtype=np.uint8))
            ui.grid(None)
            r.update()
            ui.tick()
            assert len(ui.tiles) == 12
            ui.h.db.close()
        r.destroy()
    else:
        App(r)
        r.mainloop()

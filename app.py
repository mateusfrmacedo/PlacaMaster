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
from badges import badge
import updater, subprocess
from core import Visits, lookup_placafipe
import webbrowser
from tkinter import simpledialog
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import cv2, keyring
import cameras
import zoom
from theme import BG, CARD, TEXT, MINT, FONT, controls as apply_theme
from PIL import Image, ImageTk
from core import History, url, read_plate, lookup, FIELDS, json, datetime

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


class App:
    def __init__(self, r):
        self.r = r
        r.title("PlacaMaster " + updater.VERSION)
        if sys.platform == "win32":
            icon = Image.open(Path(__file__).parent / "assets" / "PlacaMaster.png")
            self.icons = [
                ImageTk.PhotoImage(icon.resize((n, n), Image.Resampling.LANCZOS))
                for n in (16, 32, 48, 64, 256)
            ]
            r.iconphoto(True, *self.icons)
        r.geometry("1360x800")
        r.minsize(930, 580)
        r.configure(bg=BG)
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            ".",
            font=(FONT, 11),
            background=CARD,
            foreground=TEXT,
            fieldbackground=BG,
            bordercolor=CARD,
        )
        self.full_icon = apply_theme(r, style)
        style.configure(
            "Treeview", rowheight=52, background=BG, fieldbackground=BG, foreground=TEXT
        )
        style.configure("Treeview.Heading", background=CARD, foreground=MINT)
        style.map("Treeview", background=[("selected", "#26506a")])
        ROOT.mkdir(exist_ok=True)
        self.h = History(DB)
        self.q = queue.Queue()
        self.jobs = queue.Queue()
        self.cams = {
            i: Camera(i, n, self.h.area(i))
            for i, n in self.h.db.execute("SELECT * FROM cams")
        }
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", BG)],
            foreground=[("readonly", TEXT)],
        )
        style.configure("Treeview.Heading", padding=4)
        self.page = 0
        self.period = ""
        self.day = datetime.now().date()
        self.focus = None
        self.topbar = bar = tk.Frame(r, bg=BG)
        bar.pack(fill="x", padx=14, pady=14)
        tk.Label(bar, text="PlacaMaster", bg=BG, fg=MINT, font=(FONT, 19, "bold")).pack(
            side="left", padx=8
        )
        self.status = tk.Label(bar, text="Iniciando IA…", bg=BG, fg=TEXT)
        self.status.pack(side="left")

        def button(parent, label, fn, style="Bar.TButton"):
            widget = ttk.Button(parent, text=label, command=fn, style=style)
            widget.pack(side="right", padx=4)
            return widget

        button(bar, "+ Câmera", self.setup, "Add.TButton")
        self.panel_btn = button(bar, "Ocultar painel", self.toggle_panel)
        button(bar, "Excel", self.export)
        self.update_btn = ttk.Button(
            bar, text="Atualizações", command=self.check_update, style="Bar.TButton"
        )
        self.update_btn.pack(side="right", padx=3)
        self.release = None
        self.busy = False
        if getattr(sys, "frozen", False) and "--test" not in sys.argv:
            r.after(5000, self.periodic_check)
        self.sidebar = side = ttk.Frame(r, padding=12, width=428)
        side.pack(side="right", fill="y", padx=(0, 14), pady=(0, 14))
        side.pack_propagate(False)
        top = ttk.Frame(side)
        top.pack(fill="x")
        ttk.Label(top, text="Passagens", font=(FONT, 15, "bold")).pack(side="left")
        self.range = ttk.Combobox(
            top,
            state="readonly",
            values=["Hoje", "Este mês", "Dia…", "Mês…", "Histórico"],
            width=11,
        )
        self.range.current(0)
        self.range.pack(side="right")
        self.range.bind("<<ComboboxSelected>>", self.choose)
        self.period = self.day.isoformat()
        self.range_index = 0
        ttk.Label(side, text="Buscar placa ou proprietário").pack(
            anchor="w", pady=(10, 3)
        )
        self.search = ttk.Entry(side)
        self.search.pack(fill="x")
        self.search.bind("<KeyRelease>", self.reset)
        self.note = ttk.Label(side, foreground=MINT)
        self.note.pack(anchor="w", pady=8)
        self.info = ttk.Label(side, wraplength=392)
        self.info.pack(side="bottom", anchor="w")
        controls = ttk.Frame(side)
        controls.pack(side="bottom", fill="x", pady=6)
        self.owner_btn = ttk.Button(controls, text="Proprietário", command=self.owner)
        self.owner_btn.pack(side="left")
        self.fipe_btn = ttk.Button(controls, text="FIPE", width=5, command=self.consult)
        self.fipe_btn.pack(side="left", padx=6)
        self.fipe_btn.bind("<Button-3>", self.forget_token)
        self.next = ttk.Button(
            controls, text="›", width=2, command=lambda: self.flip(1)
        )
        self.prev = ttk.Button(
            controls, text="‹", width=2, command=lambda: self.flip(-1)
        )
        for btn in (self.next, self.prev):
            btn.pack(side="right", padx=1)
        area = ttk.Frame(side)
        area.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(
            area, columns=("Veículo", "Horário"), selectmode="browse"
        )
        self.tree.heading("#0", text="Placa")
        self.tree.column("#0", width=146, minwidth=146, stretch=False)
        for k, w in zip(self.tree["columns"], [116, 110]):
            self.tree.heading(k, text=k)
            self.tree.column(k, width=w, anchor="center")
        scroll = ttk.Scrollbar(area, command=self.tree.yview)
        scroll.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.detail)
        self.tree.bind("<Double-Button-1>", self.filter_plate)
        self.wall = tk.Frame(r, bg=BG)
        self.wall.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.panel_visible = True
        r.bind("<Escape>", lambda e: self.grid(None) if self.focus else None)
        self.grid(None)
        self.refresh()
        self.clean()
        start(self.analyze)
        start(self.enrich)
        self.tick()

    def clean(self):
        self.h.prune()
        self.r.after(86400000, self.clean)

    def rename(self, cam):
        name = simpledialog.askstring(
            "Renomear câmera", "Nome", initialvalue=cam.name, parent=self.r
        )
        if name and name.strip():
            with self.h.db:
                self.h.db.execute(
                    "UPDATE cams SET name=? WHERE id=?", (name.strip(), cam.id)
                )
            cam.name = name.strip()

    def set_area(self, cam, area):
        self.h.set_area(cam.id, area)
        cam.area = area

    def edit_area(self, cam):
        frame = cam.frame
        if frame is None:
            messagebox.showinfo(
                "Área de leitura",
                "Aguarde a câmera receber vídeo para selecionar uma área.",
                parent=self.r,
            )
            return
        return zoom.Editor(self.r, cam, frame[1], lambda area: self.set_area(cam, area))

    def camera_menu(self, event, cam):
        menu = tk.Menu(self.r, tearoff=False)
        menu.add_command(
            label="Sair da tela cheia" if self.focus else "Tela cheia",
            command=lambda: self.grid(None if self.focus else cam),
        )
        menu.add_command(
            label="Zoom e área de leitura", command=lambda: self.edit_area(cam)
        )
        if cam.area:
            menu.add_command(
                label="Voltar à imagem inteira",
                command=lambda: self.set_area(cam, None),
            )
        menu.add_separator()
        menu.add_command(label="Renomear", command=lambda: self.rename(cam))
        menu.add_command(label="Configurar", command=lambda: self.setup(cam))
        menu.tk_popup(event.x_root, event.y_root)

    def setup(self, cam=None):
        from cameras import (
            INTEL,
            RTSP,
            USB,
            IPHONE,
            KINDS,
            devices,
            decode,
            encode,
            intel_fields,
        )

        w = tk.Toplevel(self.r)
        w.title("Configurar câmera" if cam else "Adicionar câmera")
        w.configure(bg=CARD)
        w.grab_set()
        box = ttk.Frame(w, padding=16)
        box.pack(fill="both", expand=True)
        box.columnconfigure(1, weight=1)
        id = cam.id if cam else uuid.uuid4().hex
        original = ""
        mode = INTEL
        if cam:
            try:
                mode, original = decode(keyring.get_password("PlacaMaster", id) or "")
            except Exception:
                messagebox.showwarning(
                    "Conexão",
                    "Não foi possível recuperar a configuração. Preencha novamente para substituir.",
                    parent=w,
                )

        def field(parent, i, label, value="", hidden=False):
            ttk.Label(parent, text=label).grid(
                row=i, column=0, pady=7, padx=(0, 12), sticky="w"
            )
            e = ttk.Entry(parent, width=38, show="*" if hidden else "")
            e.insert(0, value)
            e.grid(row=i, column=1, sticky="ew", pady=4)
            return e

        name = field(box, 0, "Nome", cam.name if cam else "")
        ttk.Label(box, text="Fonte").grid(row=1, column=0, sticky="w", pady=7)
        combo = ttk.Combobox(box, values=KINDS, state="readonly", width=36)
        combo.set(mode)
        combo.grid(row=1, column=1, sticky="ew")
        body = ttk.Frame(box)
        body.grid(row=2, columnspan=2, sticky="ew", pady=7)
        body.columnconfigure(1, weight=1)
        feedback = tk.Label(box, bg=CARD, fg=MINT, wraplength=390, justify="left")
        feedback.grid(row=3, columnspan=2, sticky="ew")
        entries = []
        choices = []
        picker = None

        def render(*_):
            nonlocal picker, choices
            feedback.config(text="", image="")
            feedback.photo = None
            for child in body.winfo_children():
                child.destroy()
            entries.clear()
            kind = combo.get()
            if kind == INTEL:
                values = (
                    intel_fields(original)
                    if mode == INTEL and original
                    else ["", "", "", "1", "0"]
                )
                for i, (label, v) in enumerate(
                    zip(
                        [
                            "IP ou host:porta",
                            "Usuário",
                            "Senha",
                            "Canal DVR",
                            "Fluxo (0 ou 1)",
                        ],
                        values,
                    )
                ):
                    entries.append(field(body, i, label, v, i == 2))
            elif kind == RTSP:
                entry = field(
                    body, 0, "URL RTSP", original if mode == RTSP else "", True
                )
                entries.append(entry)
                controls = ttk.Frame(body)
                controls.grid(row=1, column=1, sticky="w")

                def paste():
                    try:
                        value = w.clipboard_get().strip()
                    except tk.TclError:
                        return
                    entry.delete(0, "end")
                    entry.insert(0, value)

                def show():
                    entry.config(show="" if entry.cget("show") else "*")
                    toggle.config(text="Mostrar" if entry.cget("show") else "Ocultar")

                ttk.Button(controls, text="Colar", command=paste).pack(side="left")
                toggle = ttk.Button(controls, text="Mostrar", command=show)
                toggle.pack(side="left", padx=5)
                ttk.Label(
                    body,
                    text="No celular, inicie a transmissão. Cole aqui a URL com rtsp://.",
                    wraplength=395,
                ).grid(row=2, columnspan=2, sticky="w", pady=9)
            else:
                ttk.Label(body, text="Dispositivo").grid(
                    row=0, column=0, sticky="w", padx=(0, 12)
                )
                picker = ttk.Combobox(body, state="readonly", width=36)
                picker.grid(row=0, column=1, sticky="ew")

                def reload():
                    nonlocal choices
                    try:
                        choices = [
                            d for d in devices() if d.continuity == (kind == IPHONE)
                        ]
                    except Exception:
                        choices = []
                    picker.configure(
                        values=[f"{d.index+1} · {d.name}" for d in choices]
                    )
                    picker.set(
                        "Nenhum dispositivo encontrado"
                        if not choices
                        else "Selecione a câmera"
                    )
                    for i, d in enumerate(choices):
                        if d.uid == original or (len(choices) == 1 and not cam):
                            picker.current(i)

                ttk.Button(body, text="Atualizar lista", command=reload).grid(
                    row=1, column=1, sticky="w", pady=6
                )
                hint = (
                    "Aproxime o iPhone do Mac e ative a Câmera de Continuidade."
                    if kind == IPHONE
                    else "Conecte a webcam e permita acesso à câmera no sistema."
                )
                ttk.Label(body, text=hint, wraplength=390).grid(
                    row=2, columnspan=2, sticky="w"
                )
                reload()

        combo.bind("<<ComboboxSelected>>", render)
        render()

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
                self.h.set_area(id, None)
                del self.cams[id]
                finish()

        def get_source():
            uid = None
            if combo.get() in (USB, IPHONE) and picker.current() >= 0:
                uid = choices[picker.current()].uid
            return encode(combo.get(), [e.get() for e in entries], uid)

        def test_video():
            try:
                source = get_source()
            except ValueError as exc:
                feedback.config(text=str(exc), fg="#ffba86", image="")
                return
            feedback.config(text="Conectando…", fg=TEXT, image="")
            test_btn.configure(state="disabled")
            result = queue.Queue()

            def read():
                try:
                    result.put(cameras.preview(source))
                except Exception:
                    result.put(None)

            def show_result():
                if result.empty():
                    w.after(100, show_result)
                    return
                test_btn.configure(state="normal")
                frame = result.get()
                try:
                    current = get_source()
                except ValueError:
                    current = None
                if current != source:
                    feedback.config(text="", image="")
                    return
                if frame is None:
                    hint = (
                        "Confira a URL, a rede e a transmissão no celular."
                        if combo.get() == RTSP
                        else "Confira os dados e o acesso à câmera."
                    )
                    feedback.config(text="Sem vídeo. " + hint, fg="#ffba86")
                    return
                h, width = frame.shape[:2]
                image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                image.thumbnail((360, 175))
                feedback.photo = ImageTk.PhotoImage(image)
                feedback.config(
                    image=feedback.photo,
                    text=f"Vídeo recebido  ·  {width} × {h}",
                    compound="top",
                    fg=MINT,
                )

            start(read)
            w.after(100, show_result)

        def save():
            n = name.get().strip()
            try:
                if not n:
                    raise ValueError("Informe um nome para a câmera.")
                source = get_source()
            except ValueError as exc:
                feedback.config(text=str(exc), fg="#ffba86", image="")
                return
            try:
                keyring.set_password("PlacaMaster", id, source)
            except Exception:
                return messagebox.showerror(
                    "Credenciais", "Falha ao salvar no cofre do sistema.", parent=w
                )
            self.h.db.execute("REPLACE INTO cams VALUES(?,?)", (id, n))
            if cam and cameras.decode(source) != (mode, original):
                self.h.set_area(id, None)
            self.cams[id] = Camera(id, n, self.h.area(id))
            finish()

        if cam:
            ttk.Button(box, text="Remover", command=remove).grid(
                row=4, column=0, sticky="w"
            )
        actions = ttk.Frame(box)
        actions.grid(row=4, column=1, sticky="e", pady=(10, 0))
        test_btn = ttk.Button(actions, text="Testar conexão", command=test_video)
        test_btn.pack(side="left", padx=8)
        ttk.Button(actions, text="Salvar", command=save, style="Primary.TButton").pack(
            side="left"
        )
        name.focus_set()

    def toggle_panel(self):
        self.panel_visible = not self.panel_visible
        self.panel_btn.configure(
            text="Ocultar painel" if self.panel_visible else "Mostrar painel"
        )
        self.arrange()

    def arrange(self):
        self.wall.pack_forget()
        self.sidebar.pack_forget()
        if self.focus:
            self.topbar.pack_forget()
            self.wall.pack(fill="both", expand=True)
        else:
            self.topbar.pack(fill="x", padx=14, pady=14)
            if self.panel_visible:
                self.sidebar.pack(side="right", fill="y", padx=(0, 14), pady=(0, 14))
            self.wall.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    def grid(self, focus):
        self.focus = focus
        self.arrange()
        self.r.attributes("-fullscreen", bool(focus))
        for child in self.wall.winfo_children():
            child.destroy()
        self.tiles = {}
        board = tk.Frame(self.wall, bg=BG)
        board.pack(fill="both", expand=True)
        if not self.cams:
            ttk.Button(
                board,
                text="+  Conectar primeira câmera",
                command=self.setup,
                style="Add.TButton",
            ).place(relx=0.5, rely=0.5, anchor="center")
            return
        cams = [focus] if focus else list(self.cams.values())
        cols = math.ceil(math.sqrt(len(cams)))
        for i, c in enumerate(cams):
            y, x = divmod(i, cols)
            board.rowconfigure(y, weight=1, uniform="a")
            board.columnconfigure(x, weight=1, uniform="b")
            tile = tk.Frame(board, bg=CARD)
            tile.grid(
                row=y,
                column=x,
                sticky="nsew",
                padx=0 if focus else 4,
                pady=0 if focus else 4,
            )
            tile.pack_propagate(False)
            bar = tk.Frame(tile, bg=CARD)
            if not focus:
                bar.pack(fill="x")
            options = tk.Label(bar, text="  •••  ", bg=CARD, fg=TEXT, cursor="hand2")
            options.pack(side="right", ipady=4)
            options.bind("<Button-1>", lambda e, c=c: self.camera_menu(e, c))
            expand = tk.Label(
                bar, image=self.full_icon, bg=CARD, cursor="hand2", padx=4
            )
            expand.pack(side="right", padx=4)
            expand.bind("<Button-1>", lambda e, c=c: self.grid(c))
            zoom_button = tk.Label(
                bar, text="Zoom", bg=CARD, fg=TEXT, cursor="hand2", padx=6
            )
            zoom_button.pack(side="right", ipady=4)
            zoom_button.bind("<Button-1>", lambda e, c=c: self.edit_area(c))
            title = tk.Label(bar, bg=CARD, fg=MINT, cursor="hand2")
            title.bind("<Button-1>", lambda e, c=c: self.rename(c))
            title.pack(side="left")
            v = tk.Label(
                tile,
                bg="#05090e",
                fg=TEXT,
                cursor="hand2",
                bd=0,
                padx=0,
                pady=0,
                highlightthickness=0,
            )
            v.zoom_button = zoom_button
            v.pack(fill="both", expand=True)
            v.bind("<Double-Button-1>", lambda e, c=c: self.grid(None if focus else c))
            v.bind("<Button-3>", lambda e, c=c: self.camera_menu(e, c))
            if sys.platform == "darwin":
                v.bind("<Button-2>", lambda e, c=c: self.camera_menu(e, c))
            if focus:
                exit_btn = ttk.Button(
                    tile,
                    text="Sair da tela cheia   Esc",
                    style="Bar.TButton",
                    command=lambda: self.grid(None),
                )

                def reveal(event=None):
                    if getattr(v, "hide_job", None):
                        v.after_cancel(v.hide_job)
                    exit_btn.place(relx=1, x=-18, y=16, anchor="ne")
                    v.hide_job = v.after(2200, exit_btn.place_forget)

                v.bind("<Motion>", reveal)
                exit_btn.bind("<Enter>", lambda e: v.after_cancel(v.hide_job))
                exit_btn.bind("<Leave>", reveal)
                reveal()
            self.tiles[c] = (title, v)

    def periodic_check(self):
        if not self.busy:
            self.check_update(True)
        self.r.after(86400000, self.periodic_check)

    def check_update(self, quiet=False):
        if self.busy:
            return
        if self.release and not quiet:
            self.offer_update()
            return
        self.busy = True
        if not quiet:
            self.update_btn.config(text="Verificando…", state="disabled")

        def run():
            try:
                self.q.put(("check", (quiet, updater.latest())))
            except Exception:
                self.q.put(("check", (quiet, False)))

        start(run)

    def offer_update(self):
        release = self.release
        self.busy = True
        ok = messagebox.askyesno(
            "Atualizar PlacaMaster",
            f"Versão {updater.VERSION} → {release['version']}  ({release['size']/1e6:.0f} MB)\n\n{release['notes']}\n\nBaixar e abrir o instalador? Após verificar o arquivo, o monitoramento será interrompido até reabrir o programa.",
            parent=self.r,
        )
        if not ok:
            self.busy = False
            return
        self.update_btn.config(text="Baixando…", state="disabled")

        def run():
            try:
                path = updater.download(
                    release, ROOT / "updates", lambda n: self.q.put(("progress", n))
                )
                self.q.put(("install", path))
            except Exception:
                self.q.put(("install", None))

        start(run)

    def tick(self):
        if self.day != datetime.now().date():
            self.day = datetime.now().date()
            if self.range_index in (0, 1):
                self.choose()

        while not self.q.empty():
            k, msg = self.q.get()
            if k == "check":
                quiet, result = msg
                self.busy = False
                if result is not False:
                    self.release = result
                self.update_btn.config(
                    text=(
                        "Atualizar " + self.release["version"]
                        if self.release
                        else "Atualizações"
                    ),
                    state="normal",
                )
                if not quiet:
                    if result:
                        self.offer_update()
                    elif result is False:
                        messagebox.showwarning(
                            "Atualizações",
                            "Não foi possível verificar a versão no GitHub. Tente novamente mais tarde.",
                        )
                    else:
                        messagebox.showinfo(
                            "Atualizações",
                            "Você já tem a versão atual (" + updater.VERSION + ").",
                        )
            elif k == "progress":
                self.update_btn.config(text=f"Baixando {msg}%")
            elif k == "install":
                try:
                    if not msg:
                        raise OSError()
                    if sys.platform == "darwin":
                        subprocess.run(["/usr/bin/open", str(msg)], check=True)
                    else:
                        subprocess.Popen([str(msg)], cwd=str(msg.parent))
                except (OSError, subprocess.CalledProcessError):
                    self.busy = False
                    self.release = None
                    self.update_btn.config(text="Atualizações", state="normal")
                    messagebox.showerror(
                        "Atualizações",
                        "Falha ao baixar, verificar ou abrir o instalador. Tente novamente.",
                    )
                else:
                    for cam in self.cams.values():
                        cam.running = False
                    self.h.db.close()
                    self.r.destroy()
                    return
            elif k == "refresh":
                self.refresh()
            elif k == "api":
                self.info.config(text=msg)
            elif k == "notice":
                messagebox.showinfo("PlacaMaster", msg)
            else:
                self.status.config(text=msg)
        for c, (title, v) in self.tiles.items():
            title.config(text="  " + c.name)
            v.zoom_button.config(
                text="Zoom ✓" if c.area else "Zoom", fg=MINT if c.area else TEXT
            )
            f = c.frame
            if f is None:
                v.config(image="", text=c.state)
                v.last = None
            elif getattr(v, "last", None) != (
                f[0],
                c.area,
                v.winfo_width(),
                v.winfo_height(),
            ):
                v.last = (f[0], c.area, v.winfo_width(), v.winfo_height())
                a = zoom.crop(f[1], c.area)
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
        visits = Visits()
        visits.active = {
            p: datetime.fromisoformat(t)
            for p, t in hist.db.execute(
                "SELECT plate,max(stamp) FROM events WHERE stamp>=datetime('now','localtime','-5 minutes') GROUP BY plate"
            )
        }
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
                        hist.add(f[0], c.name, p, s)
                        self.q.put(("refresh", ""))
                        token = os.getenv("PLACAFIPE_BR_TOKEN") or os.getenv(
                            "API_PLACAS_TOKEN"
                        )
                        if token and not hist.vehicle(p):
                            self.jobs.put((p, token, False))
                    self.q.put(("status", "IA ativa"))
                except Exception:
                    self.q.put(("status", "Erro de leitura ou gravação"))
                    time.sleep(1)
            time.sleep(0.06)
            visits.expire(datetime.now())

    def forget_token(self, event):
        if messagebox.askyesno(
            "API Placas", "Excluir a chave manual deste computador?", parent=self.r
        ):
            try:
                keyring.delete_password("PlacaMaster", "api-placas")
            except keyring.errors.PasswordDeleteError:
                pass
            except Exception:
                messagebox.showerror("API Placas", "Falha ao excluir a chave.")

    def consult(self):
        selected = self.tree.focus()
        plate, _, _, snapshot = self.data[selected]
        win = tk.Toplevel(self.r)
        win.title("Veículo • " + plate)
        win.configure(bg=CARD)
        win.grab_set()
        frame = ttk.Frame(win, padding=16)
        frame.pack(fill="both", expand=True)
        entries = []
        saved = self.h.vehicle(plate)
        info = saved if saved is not None else snapshot

        def open_site():
            win.clipboard_clear()
            win.clipboard_append(plate)
            if not webbrowser.open("https://placafipe.com/"):
                messagebox.showwarning(
                    "Placa copiada", "Abra placafipe.com e cole a placa.", parent=win
                )

        ttk.Button(
            frame, text="Copiar " + plate + " e abrir PlacaFipe.com", command=open_site
        ).grid(row=0, columnspan=2, sticky="ew", pady=(0, 10))
        for i, (field, value) in enumerate(zip(FIELDS, info), 1):
            ttk.Label(frame, text=field).grid(row=i, column=0, sticky="w", padx=(0, 10))
            entry = ttk.Entry(frame, width=32)
            entry.insert(0, value)
            entry.grid(row=i, column=1, pady=3)
            entries.append(entry)

        def save():
            values = [e.get().strip() for e in entries]
            if not any(values[:5]) or (values[5] and not values[6]):
                return messagebox.showwarning(
                    "Cadastro",
                    "Informe os dados do veículo e, se houver valor FIPE, a referência.",
                    parent=win,
                )
            self.h.save_vehicle(
                plate, values, datetime.now().strftime("%Y-%m"), int(selected)
            )
            win.destroy()
            self.refresh()

        def api():
            if saved and saved[5]:
                messagebox.showinfo(
                    "FIPE",
                    "Já existe uma cotação salva neste mês. Confira os campos do cadastro.",
                    parent=win,
                )
                return
            win.destroy()
            self.paid_lookup(plate, selected)

        ttk.Button(frame, text="API paga", command=api).grid(
            row=8, column=0, pady=(12, 0)
        )
        ttk.Button(frame, text="Salvar veículo", command=save).grid(
            row=8, column=1, sticky="e", pady=(12, 0)
        )

    def paid_lookup(self, plate, selected):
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
            token = simpledialog.askstring(
                "API Placas",
                "Chave da API Placas para consultas manuais",
                show="*",
                parent=self.r,
            )
            if not token or not token.strip():
                return
            token = token.strip()
            try:
                keyring.set_password("PlacaMaster", "api-placas", token)
            except Exception:
                messagebox.showwarning("API Placas", "Não foi possível salvar a chave.")
        if messagebox.askyesno(
            "Consulta veicular",
            f"Consultar {plate} via {provider}? Uma nova consulta pode gerar cobrança.",
            parent=self.r,
        ):
            self.info.config(text="Consultando " + plate + "…")
            self.jobs.put((plate, token, True, selected))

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
                        "SELECT info FROM quotes WHERE plate=? AND month=?", (p, month)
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

    def choose(self, event=None):
        idx = self.range.current()
        if idx in (2, 3):
            fmt = "%d/%m/%Y" if idx == 2 else "%m/%Y"
            v = simpledialog.askstring(
                "Período",
                "Dia (DD/MM/AAAA)" if idx == 2 else "Mês (MM/AAAA)",
                initialvalue=datetime.now().strftime(fmt),
                parent=self.r,
            )
            try:
                self.period = datetime.strptime(v or "", fmt).strftime(
                    "%Y-%m-%d" if idx == 2 else "%Y-%m"
                )
            except ValueError:
                self.range.current(self.range_index)
                if v:
                    messagebox.showerror("Período", "Data inválida")
                return
        else:
            self.period = {0: self.day.isoformat(), 1: self.day.isoformat()[:7], 4: ""}[
                idx
            ]
        self.range_index = idx
        self.reset()

    def reset(self, *args):
        self.page = 0
        self.refresh()
        self.tree.yview_moveto(0)

    def flip(self, n):
        self.page += n
        self.refresh()
        self.tree.yview_moveto(0)

    def filter_plate(self, event):
        key = self.tree.identify_row(event.y)
        if key in self.data:
            self.search.delete(0, "end")
            self.search.insert(0, self.data[key][0])
            self.reset()

    def owner(self):
        p, name, *_ = self.data[self.tree.focus()]
        value = simpledialog.askstring(
            p, "Proprietário", initialvalue=name, parent=self.r
        )
        if value is not None:
            self.h.owner(p, value)
            self.refresh()

    def refresh(self):
        old = self.tree.focus()
        term = self.search.get().strip()
        total = self.h.counts(term, self.period)
        self.page = min(self.page, max(0, (total - 1) // 100))
        self.prev.config(state="normal" if self.page else "disabled")
        self.next.config(
            state="normal" if total > (self.page + 1) * 100 else "disabled"
        )
        self.tree.delete(*self.tree.get_children())
        self.data = {}
        self.images = {}
        for i, t, c, p, s, name, *info in self.h.rows(
            term, 100, self.period, self.page * 100
        ):
            self.data[str(i)] = (p, name, c, info)
            self.images[p] = badge(p)
            self.tree.insert(
                "",
                "end",
                iid=str(i),
                image=self.images[p],
                values=(
                    (name or c)[:19],
                    t.strftime("%d/%m  %H:%M"),
                ),
            )
        label = "/".join(reversed(self.period.split("-"))) or "Tudo"
        self.note.config(text=f"{label}    •    Passagens  {total}")
        if self.data:
            key = old if old in self.data else next(iter(self.data))
            self.tree.selection_set(key)
            self.tree.focus(key)
        self.detail()

    def detail(self, *args):
        item = self.data.get(self.tree.focus())
        for btn in (self.owner_btn, self.fipe_btn):
            btn.config(state="normal" if item else "disabled")
        if not item:
            self.info.config(text="Sem passagens")
            return
        p, name, c, info = item
        self.info.config(
            text="  •  ".join(
                [x for x in [p, name, c] if x]
                + [k + " " + v for k, v in zip(FIELDS, info) if v]
            )
        )

    def export(self):
        term = self.search.get().strip()
        period = self.period
        path = filedialog.asksaveasfilename(
            defaultextension=".xlsx", initialfile="Passagens.xlsx"
        )
        if not path:
            return

        def run():
            try:
                History(DB).export(path, term, period)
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
            ui = App(r)
            ui.cams = {i: Camera(i, str(i)) for i in range(12)}
            for cam in ui.cams.values():
                cam.frame = (datetime.now(), np.zeros((90, 160, 3), dtype=np.uint8))
            for plate in ("ABC1234", "ABC1D23"):
                ui.h.add(datetime.now(), "Entrada", plate, 0.98)
            ui.refresh()
            assert len(ui.images) == 2
            ui.grid(None)
            r.update()
            ui.tick()
            assert len(ui.tiles) == 12
            ui.toggle_panel()
            assert not ui.sidebar.winfo_manager()
            ui.toggle_panel()
            ui.grid(ui.cams[0])
            assert not ui.sidebar.winfo_manager() and not ui.topbar.winfo_manager()
            ui.grid(None)
            r.update()
            assert ui.sidebar.winfo_manager() == "pack"
            editor = ui.edit_area(ui.cams[0])
            r.update()
            editor.canvas.event_generate("<ButtonPress-1>", x=10, y=10)
            editor.canvas.event_generate("<ButtonRelease-1>", x=130, y=70)
            editor.commit()
            assert ui.cams[0].area and ui.h.area(0) == ui.cams[0].area
            ui.tick()
            ui.set_area(ui.cams[0], None)
            assert ui.h.area(0) is None
            ui.h.db.close()
        r.destroy()
    else:
        App(r)
        r.mainloop()

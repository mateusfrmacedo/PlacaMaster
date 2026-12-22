import json, re, sqlite3, statistics, os, urllib.request
from datetime import datetime, timedelta
from urllib.parse import quote
from openpyxl import Workbook

FIELDS = ["Modelo", "Cor", "Tipo", "Espécie", "Ano modelo", "FIPE", "Referência"]


def url(host, user, password, channel, stream):
    return f"rtsp://{quote(user,safe='')}:{quote(password,safe='')}@{host}/cam/realmonitor?channel={channel}&subtype={stream}"


def read_plate(ocr, limit):
    if not ocr or not ocr.confidence:
        return
    plate = re.sub(r"[- ]", "", ocr.text.upper())
    c = ocr.confidence
    if not plate:
        return
    score = statistics.mean(c[: len(plate)]) if isinstance(c, list) else float(c)
    if score >= limit / 100 and re.fullmatch("[A-Z]{3}[0-9][A-Z0-9][0-9]{2}", plate):
        return plate, score


def details(data):
    d = data.get("data") or data.get("dados") or data
    b = d.get("basico", d)
    f = d.get("fipe") or {}
    if isinstance(f, dict):
        f = f.get("dados", f)
    if isinstance(f, list):
        f = f[0] if len(f) == 1 else {}

    def field(obj, *keys):
        for k in keys:
            if isinstance(obj.get(k), (str, int, float)):
                return str(obj[k])
        return ""

    return [
        field(b, "modelo", "MODELO", "marcaModelo", "marca_modelo"),
        field(b, "cor", "COR"),
        field(b, "tipoVeiculo", "tipo_veiculo", "tipo"),
        field(b, "especie", "especieVeiculo"),
        field(b, "anoModelo", "ano_modelo", "ano"),
        field(f, "valor", "preco", "texto_valor", "Valor"),
        field(f, "mesReferencia", "mes_referencia", "referencia"),
    ]


def lookup(plate, token):
    req = urllib.request.Request(
        "https://wdapi2.com.br/v3/basico-fipe/" + plate,
        headers={"Authorization": "Bearer " + token, "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=12) as r:
        return details(json.load(r))


class History:
    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=15)
        self.db.executescript("""PRAGMA journal_mode=WAL;
 CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,stamp TEXT,camera TEXT,plate TEXT,score REAL,info TEXT);
 CREATE INDEX IF NOT EXISTS dates ON events(stamp);
 CREATE INDEX IF NOT EXISTS plates ON events(plate,stamp);
 CREATE TABLE IF NOT EXISTS cams(id TEXT PRIMARY KEY,name TEXT);
 CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v INTEGER);""")

    def add(self, when, cam, plate, score):
        with self.db:
            return self.db.execute(
                "INSERT INTO events(stamp,camera,plate,score) VALUES(?,?,?,?)",
                (when.isoformat(" ", timespec="seconds"), cam, plate, score),
            ).lastrowid

    def prune(self):
        with self.db:
            self.db.execute(
                "DELETE FROM events WHERE stamp < ?",
                ((datetime.now() - timedelta(days=100)).isoformat(" "),),
            )

    def rows(self, term="", limit=-1):
        for i, t, c, p, s, j in self.db.execute(
            "SELECT * FROM events WHERE plate LIKE ? ORDER BY id DESC LIMIT ?",
            ("%" + term + "%", limit),
        ):
            yield [
                i,
                datetime.fromisoformat(t),
                c,
                p,
                s,
                *(json.loads(j) if j else [""] * 7),
            ]

    def export(self, path, term=""):
        w = Workbook(write_only=True)
        for n, (_, t, c, p, s, *info) in enumerate(self.rows(term)):
            if n % 1000000 == 0:
                sheet = w.create_sheet("Passagens " + str(n // 1000000 + 1))
                sheet.freeze_panes = "A2"
                for col in "ABCDEFGHIJKL":
                    sheet.column_dimensions[col].width = 24
                sheet.append(
                    ["Data", "Hora", "Câmera", "Placa", "Confiança (%)", *FIELDS]
                )
            sheet.append(
                [
                    t.date(),
                    t.time(),
                    *[
                        ("'" + x if x.startswith(("=", "+", "-", "@")) else x)
                        for x in [c, p]
                    ],
                    round(s * 100, 2),
                    *[("'" + x if x.startswith("=") else x) for x in info],
                ]
            )
        if not w.worksheets:
            raise ValueError("Sem registros")
        w.save(path)

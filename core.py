import json, re, sqlite3, statistics, os, urllib.request
from datetime import datetime, timedelta
from urllib.parse import quote
from openpyxl import Workbook

FIELDS = ["Modelo", "Cor", "Tipo", "Espécie", "Ano modelo", "FIPE", "Referência"]


def url(host, user, password, channel, stream):
    return f"rtsp://{quote(user,safe='')}:{quote(password,safe='')}@{host}/cam/realmonitor?channel={channel}&subtype={stream}"


def read_plate(ocr):
    if not ocr or not ocr.confidence:
        return
    plate = re.sub(r"[- ]", "", ocr.text.upper())
    c = ocr.confidence
    if not plate or (isinstance(c, list) and (len(c) < 7 or min(c[:7]) < 0.75)):
        return
    score = statistics.mean(c[: len(plate)]) if isinstance(c, list) else float(c)
    if score >= 0.90 and re.fullmatch("[A-Z]{3}[0-9][A-Z0-9][0-9]{2}", plate):
        return plate, score


class Visits:
    """Confirm on distinct frames and merge sightings across cameras."""

    def __init__(self):
        self.pending = {}
        self.active = {}

    def accept(self, cam, stamp, plate):
        key = cam, plate
        if plate in self.active and (stamp - self.active[plate]).total_seconds() < 300:
            self.active[plate] = max(stamp, self.active[plate])
            return False
        previous = self.pending.get(key)
        if previous is None or (stamp - previous).total_seconds() > 8:
            self.pending[key] = stamp
            return False
        if stamp <= previous:
            return False
        self.pending.pop(key)
        self.active[plate] = stamp
        return True

    def expire(self, now):
        for group, seconds in ((self.active, 300), (self.pending, 8)):
            for key in list(group):
                if (now - group[key]).total_seconds() > seconds:
                    del group[key]


def details(data):
    d = data.get("data") or data.get("dados") or data
    b = d.get("basico", d)
    b = b.get("dados", b) if isinstance(b, dict) else {}
    f = d.get("fipe") or {}
    if isinstance(f, dict):
        f = f.get("dados", f.get("data", f))
    if isinstance(f, list):
        f = f[0] if len(f) == 1 else {}

    def field(obj, *keys):
        if not isinstance(obj, dict):
            return ""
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
        field(f, "valor", "preco", "texto_valor", "Valor", "valor_fipe", "valorFipe"),
        field(f, "mesReferencia", "mes_referencia", "referencia"),
    ]


def lookup(plate, token):
    req = urllib.request.Request(
        "https://wdapi2.com.br/v3/basico-fipe/" + plate,
        headers={"Authorization": "Bearer " + token, "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=12) as r:
        return details(json.load(r))


def lookup_placafipe(plate, token):
    req = urllib.request.Request(
        "https://api.placafipe.com.br/getplacafipe",
        data=json.dumps({"placa": plate, "token": token}).encode(),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=12) as r:
        data = json.load(r)
    vehicle = data.get("informacoes_veiculo") or {}
    if str(data.get("codigo")) != "1" or not vehicle:
        raise ValueError("Sem dados")
    for obj in (data, vehicle):
        if obj.get("placa") and obj["placa"].upper().replace("-", "") != plate:
            raise ValueError("Placa divergente")
    info = details({"basico": vehicle, "fipe": data.get("fipe")})
    info[0] = " ".join(filter(None, [vehicle.get("marca"), info[0]]))
    info[2] = vehicle.get("segmento") or ""
    info[3] = vehicle.get("sub_segmento") or ""
    if info[5] and re.fullmatch(r"[0-9]+(?:[.][0-9]+)?", info[5]):
        info[5] = "R$ " + format(float(info[5]), ",.2f").translate(
            str.maketrans(".,", ",.")
        )
    return info


class History:
    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=15)
        self.db.executescript("""PRAGMA journal_mode=WAL;
 CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,stamp TEXT,camera TEXT,plate TEXT,score REAL,info TEXT);
 CREATE TABLE IF NOT EXISTS photos(event INTEGER PRIMARY KEY REFERENCES events(id) ON DELETE CASCADE, jpeg BLOB NOT NULL);
 CREATE INDEX IF NOT EXISTS dates ON events(stamp);
 CREATE INDEX IF NOT EXISTS plates ON events(plate,stamp);
 CREATE TABLE IF NOT EXISTS regions(camera TEXT PRIMARY KEY,area TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS cams(id TEXT PRIMARY KEY,name TEXT);
 CREATE TABLE IF NOT EXISTS quotes(plate TEXT,month TEXT,info TEXT,PRIMARY KEY(plate,month));
 CREATE TABLE IF NOT EXISTS vehicles(plate TEXT PRIMARY KEY, info TEXT NOT NULL, month TEXT NOT NULL);
 INSERT OR IGNORE INTO vehicles SELECT plate,info,month FROM quotes ORDER BY month DESC;
 CREATE TABLE IF NOT EXISTS owners(plate TEXT PRIMARY KEY,name TEXT NOT NULL);
 PRAGMA foreign_keys=ON;""")

    def area(self, cam):
        row = self.db.execute(
            "SELECT area FROM regions WHERE camera=?", (cam,)
        ).fetchone()
        return tuple(json.loads(row[0])) if row else None

    def set_area(self, cam, area):
        with self.db:
            if area is None:
                self.db.execute("DELETE FROM regions WHERE camera=?", (cam,))
            else:
                self.db.execute(
                    "REPLACE INTO regions VALUES(?,?)", (cam, json.dumps(area))
                )

    def vehicle(self, plate, month=None):
        row = self.db.execute(
            "SELECT info,month FROM vehicles WHERE plate=?", (plate,)
        ).fetchone()
        if row:
            fields = json.loads(row[0])
            if row[1] != (month or datetime.now().strftime("%Y-%m")):
                fields[5:] = ["", ""]
            return fields

    def save_vehicle(self, plate, info, month, selected=None):
        if not any(info):
            raise ValueError("Sem dados")
        with self.db:
            encoded = json.dumps(info)
            self.db.execute(
                "REPLACE INTO vehicles VALUES(?,?,?)", (plate, encoded, month)
            )
            self.db.execute(
                "REPLACE INTO quotes VALUES(?,?,?)", (plate, month, encoded)
            )
            self.db.execute(
                "UPDATE events SET info=? WHERE plate=? AND (info IS NULL OR id=?)",
                (encoded, plate, selected),
            )

    def add(self, when, cam, plate, score):
        with self.db:
            info = self.vehicle(plate, when.strftime("%Y-%m"))
            return self.db.execute(
                "INSERT INTO events(stamp,camera,plate,score,info) VALUES(?,?,?,?,?)",
                (
                    when.isoformat(" ", timespec="seconds"),
                    cam,
                    plate,
                    score,
                    json.dumps(info) if info else None,
                ),
            ).lastrowid

    def save_photo(self, event, jpeg):
        with self.db:
            self.db.execute("INSERT INTO photos(event,jpeg) VALUES(?,?)", (event, jpeg))

    def has_photo(self, event):
        return (
            self.db.execute("SELECT 1 FROM photos WHERE event=?", (event,)).fetchone()
            is not None
        )

    def photo(self, event):
        row = self.db.execute(
            "SELECT jpeg FROM photos WHERE event=?", (event,)
        ).fetchone()
        return row[0] if row else None

    def prune(self, expire_photo=True):
        with self.db:
            if expire_photo:
                self.db.execute(
                    "DELETE FROM photos WHERE event IN (SELECT id FROM events WHERE stamp < ?)",
                    (
                        (datetime.now() - timedelta(days=90)).isoformat(
                            " ", timespec="seconds"
                        ),
                    ),
                )
            self.db.execute(
                "DELETE FROM quotes WHERE month<>?", (datetime.now().strftime("%Y-%m"),)
            )
            self.db.execute(
                "DELETE FROM events WHERE stamp < ?",
                ((datetime.now() - timedelta(days=100)).isoformat(" "),),
            )

    def owner(self, plate, name):
        with self.db:
            if name.strip():
                self.db.execute(
                    "REPLACE INTO owners VALUES(?,?)", (plate, name.strip())
                )
            else:
                self.db.execute("DELETE FROM owners WHERE plate=?", (plate,))

    def query(self, term="", period=""):
        sql = """ FROM events e LEFT JOIN owners o USING(plate)
            WHERE stamp>=? AND stamp<? """
        args = [period, period + "~"]
        if term:
            self.db.create_function("fold", 1, lambda x: (x or "").casefold())
            sql += " AND (instr(plate,?) OR instr(fold(name),?))"
            args.extend([term.upper().replace("-", "") or term, term.casefold()])
        return sql, args

    def counts(self, term="", period=""):
        sql, args = self.query(term, period)
        return self.db.execute("SELECT count(*)" + sql, args).fetchone()[0]

    def rows(self, term="", limit=-1, period="", offset=0):
        sql, args = self.query(term, period)
        for i, t, c, p, s, j, name in self.db.execute(
            "SELECT e.*,coalesce(name,'')"
            + sql
            + " ORDER BY stamp DESC,id DESC LIMIT ? OFFSET ?",
            args + [limit, offset],
        ):
            yield [
                i,
                datetime.fromisoformat(t),
                c,
                p,
                s,
                name,
                *(json.loads(j) if j else [""] * 7),
            ]

    def export(self, path, term="", period=""):
        w = Workbook(write_only=True)
        for n, (_, t, c, p, s, *info) in enumerate(self.rows(term, period=period)):
            if n % 1000000 == 0:
                sheet = w.create_sheet("Passagens " + str(n // 1000000 + 1))
                sheet.freeze_panes = "A2"
                for col in "ABCDEFGHIJKLM":
                    sheet.column_dimensions[col].width = 24
                sheet.append(
                    [
                        "Data",
                        "Hora",
                        "Câmera",
                        "Placa",
                        "Confiança (%)",
                        "Proprietário",
                        *FIELDS,
                    ]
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

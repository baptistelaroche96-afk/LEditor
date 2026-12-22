"""L Editor : serveur local (127.0.0.1) + interface tableau, pour macOS et Windows."""
import datetime
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cdb  # noqa: E402

WINDOWS = os.name == "nt"
# _MEIPASS : dossier où PyInstaller décompresse index.html dans la version .exe
HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
if WINDOWS:
    APPDATA = Path(os.environ.get("APPDATA") or Path.home() / "AppData/Roaming")
    SUPPORT = APPDATA / "L Editor"
else:
    SUPPORT = Path.home() / "Library/Application Support/PCMEditor"
CONFIG = SUPPORT / "config.json"
BACKUPS = SUPPORT / "backups"
PORT = int(os.environ.get("LEDITOR_PORT", 8765))
TOKEN = secrets.token_hex(16)

STAT_LABELS = {
    "plain": ("PL", "Plaine"), "mountain": ("MO", "Montagne"),
    "medium_mountain": ("MM", "Moyenne montagne"), "hill": ("VAL", "Vallons"),
    "downhilling": ("DES", "Descente"), "cobble": ("PAV", "Pavés"),
    "timetrial": ("CLM", "Contre-la-montre"), "prologue": ("PRL", "Prologue"),
    "sprint": ("SPR", "Sprint"), "acceleration": ("ACC", "Accélération"),
    "endurance": ("END", "Endurance"), "resistance": ("RES", "Résistance"),
    "recuperation": ("REC", "Récupération"), "baroudeur": ("BAR", "Baroudeur"),
}
NAMED = {
    "IDcyclist": "ID", "gene_sz_lastname": "Nom", "gene_sz_firstname": "Prénom",
    "gene_i_birthdate": "Naissance", "gene_i_size": "Taille", "gene_i_weight": "Poids",
    "value_f_potentiel": "Potentiel", "value_f_current_ability": "Niveau",
    "gene_f_popularity": "Popularité", "gene_f_popularity_max": "Popularité max",
    "fkIDteam": "ID équipe", "fkIDtype_rider": "ID type",
}
PHYS = ["gene_i_birthdate", "gene_i_size", "gene_i_weight", "value_f_potentiel",
        "value_f_current_ability", "gene_f_popularity", "gene_f_popularity_max"]


def default_folder():
    """Dossier de sauvegardes le plus récent de PCM (Windows, ou CrossOver sur Mac)."""
    if WINDOWS:
        roots = [APPDATA]
    else:
        bottles = Path.home() / "Library/Application Support/CrossOver/Bottles"
        roots = bottles.glob("*/drive_c/users/*/AppData/Roaming")
    try:
        found = [p for r in roots for p in r.glob("Pro Cycling Manager */Cloud/*") if p.is_dir()]
        return str(max(found, key=lambda p: p.stat().st_mtime, default=Path.home()))
    except OSError:
        return str(Path.home())


DEFAULT_FOLDER = default_folder()


def load_config():
    try:
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    except Exception:
        return {"folder": DEFAULT_FOLDER}


def save_config(cfg):
    SUPPORT.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


class State:
    cfg = load_config()
    db = None
    file = None
    pending = 0
    lock = threading.Lock()
    windows = 0                      # fenêtres ouvertes (connexions /api/alive)
    last_seen = None                 # dernière fermeture de fenêtre
    windows_lock = threading.Lock()


def list_files(folder):
    res = []
    try:
        for p in sorted(Path(folder).glob("*.cdb")):
            st = p.stat()
            res.append({
                "name": p.name, "size": st.st_size,
                "mtime": datetime.datetime.fromtimestamp(st.st_mtime).strftime("%d/%m/%Y %H:%M"),
                "cdi": p.with_suffix(".cdi").exists(), "bkp": p.with_suffix(".bkp").exists(),
            })
    except OSError:
        pass
    return res


def lookup(db, table, key, val):
    t = db.tables.get(table)
    if not t:
        return {}
    k, v = t.column(key), t.column(val)
    if not k or not v:
        return {}
    return dict(zip(k.values, v.values))


def cyclist_extras(db, tb):
    """Colonnes calculées (lecture seule) : équipe, pays, type, âge."""
    teams = lookup(db, "DYN_team", "IDteam", "gene_sz_name")
    reg_country = lookup(db, "STA_region", "IDregion", "fkIDcountry")
    country = lookup(db, "STA_country", "IDcountry", "CONSTANT")
    rtype = lookup(db, "STA_type_rider", "IDtype_rider", "CONSTANT")
    extras = []
    col = tb.column("fkIDteam")
    if col:
        extras.append(("_team", "Équipe", [teams.get(v, "" if v == 0 else f"#{v}") for v in col.values]))
    col = tb.column("fkIDregion")
    if col:
        extras.append(("_country", "Pays", [str(country.get(reg_country.get(v), "")).upper() for v in col.values]))
    col = tb.column("fkIDtype_rider")
    if col:
        extras.append(("_type", "Type", [rtype.get(v, "") for v in col.values]))
    col = tb.column("gene_i_birthdate")
    if col:
        extras.append(("_birthyear", "Année", [v // 10000 if v > 10000 else "" for v in col.values]))
    return extras


def column_group(name):
    if name in ("IDcyclist", "gene_sz_lastname", "gene_sz_firstname"):
        return "id"
    if name.startswith("charac_i_"):
        return "stats"
    if name.startswith("limit_i_"):
        return "limits"
    if name in PHYS:
        return "phys"
    return "other"


def column_label(name):
    for prefix, grp in (("charac_i_", ""), ("limit_i_", "max ")):
        if name.startswith(prefix):
            key = name[len(prefix):]
            if key in STAT_LABELS:
                ab, full = STAT_LABELS[key]
                return (ab if not grp else ab + "↑"), (full if not grp else f"Plafond {full}")
    if name in NAMED:
        return NAMED[name], name
    return name, name


def table_payload(name):
    db = State.db
    tb = db.tables[name]
    cols = []
    is_cyc = name == "DYN_cyclist"
    for c in tb.columns:
        vals = c.values
        if c.dtype in (cdb.T_FLIST, cdb.T_ILIST):
            vals = ["(" + ",".join(f"{x:g}" for x in v) + ")" for v in vals]
        label, title = column_label(c.name) if is_cyc else (c.name, c.name)
        cols.append({
            "key": c.name, "label": label, "title": f"{title} — {cdb.TYPE_NAMES.get(c.dtype, c.dtype)}",
            "type": c.dtype, "editable": c.editable and not c.name.startswith("ID"),
            "group": column_group(c.name) if is_cyc else "other", "values": vals,
        })
    if is_cyc:
        for key, label, vals in cyclist_extras(db, tb):
            cols.append({"key": key, "label": label, "title": label + " (calculé, lecture seule)",
                         "type": -1, "editable": False, "group": "id", "values": vals})
        order = {"IDcyclist": 0, "gene_sz_lastname": 1, "gene_sz_firstname": 2,
                 "_team": 3, "_country": 4, "_type": 5, "_birthyear": 6}
        gorder = {"id": 0, "stats": 1, "limits": 2, "phys": 3, "other": 4}
        cols.sort(key=lambda c: (gorder[c["group"]], order.get(c["key"], 100)))
    return {"name": name, "nrows": tb.nrows, "columns": cols}


def apply_edits(edits, raise_limits):
    """Valide toutes les modifications puis les applique (tout ou rien)."""
    db = State.db
    prepared, errors = [], []
    for e in edits:
        tb = db.tables.get(e["table"])
        col = tb and tb.column(e["col"])
        if not col or not col.editable or not 0 <= e["row"] < tb.nrows:
            errors.append(f"Colonne/ligne invalide : {e}")
            continue
        try:
            v = col.coerce(e["value"])
            if col.name.startswith(("charac_i_", "limit_i_")) and not 0 <= v <= 100:
                raise ValueError(f"{col.name} : {v} hors limites [0, 100]")
            prepared.append((tb, col, e["row"], v))
        except ValueError as ex:
            errors.append(str(ex))
    if errors:
        return errors
    for tb, col, row, v in prepared:
        col.values[row] = v
        col.dirty = True
        if raise_limits and col.name.startswith("charac_i_"):
            lim = tb.column("limit_i_" + col.name[len("charac_i_"):])
            if lim and lim.values[row] < v:
                lim.values[row] = v
                lim.dirty = True
    return []


def save_db():
    path = Path(State.file)
    data = State.db.to_bytes()
    # contrôle : le fichier produit doit se relire
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_bytes(data)
        cdb.Database(str(tmp))
        BACKUPS.mkdir(parents=True, exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = BACKUPS / f"{path.stem}_{stamp}.cdb"
        shutil.copy2(path, backup)
        os.replace(tmp, path)  # refusé par Windows si le jeu tient le fichier ouvert
    finally:
        tmp.unlink(missing_ok=True)
    deleted = []
    for ext in (".cdi", ".bkp"):
        side = path.with_suffix(ext)
        if side.exists():
            side.unlink()
            deleted.append(side.name)
    for tb in State.db.tables.values():
        for c in tb._cols or ():
            c.dirty = False
    return {"saved": path.name, "deleted": deleted, "backup": str(backup)}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *a):
        if self.path.split("?")[0] in ("/", "/api/open", "/api/save"):
            sys.stderr.write("%s %s\n" % (datetime.datetime.now().strftime("%H:%M:%S"), fmt % a))

    def _send(self, code, body, ctype="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _auth(self):
        if self.headers.get("X-Token") != TOKEN:
            self._send(403, {"error": "jeton invalide"})
            return False
        return True

    def _alive(self):
        """Connexion gardée ouverte par la page : sa coupure signale la fermeture."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        with State.windows_lock:
            State.windows += 1
        try:
            while True:
                self.wfile.write(b":\n\n")
                time.sleep(1)
        except OSError:
            pass
        finally:
            with State.windows_lock:
                State.windows -= 1
                State.last_seen = time.monotonic()

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/":
            html = (HERE / "index.html").read_text(encoding="utf-8").replace("__TOKEN__", TOKEN)
            return self._send(200, html.encode(), "text/html")
        if u.path == "/api/ping":
            return self._send(200, {"app": "pcmeditor"})
        if u.path == "/api/alive":
            return self._alive()
        if u.path == "/api/pending":  # lu par la fenêtre native avant fermeture
            return self._send(200, {"pending": State.pending})
        if not self._auth():
            return
        if u.path == "/api/state":
            folder = State.cfg.get("folder", DEFAULT_FOLDER)
            tables = []
            if State.db:
                tables = [{"name": n, "rows": t.nrows} for n, t in State.db.tables.items()]
            return self._send(200, {"folder": folder, "files": list_files(folder),
                                    "file": State.file and Path(State.file).name, "tables": tables})
        if u.path == "/api/table":
            name = parse_qs(u.query).get("name", ["DYN_cyclist"])[0]
            with State.lock:
                if not State.db or name not in State.db.tables:
                    return self._send(404, {"error": "table introuvable"})
                return self._send(200, table_payload(name))
        self._send(404, {"error": "inconnu"})

    def do_POST(self):
        if not self._auth():
            return
        n = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(n) or b"{}")
        p = urlparse(self.path).path
        try:
            with State.lock:
                if p == "/api/folder":
                    folder = os.path.expanduser(body["folder"].strip())
                    if not os.path.isdir(folder):
                        return self._send(400, {"error": "Dossier introuvable"})
                    State.cfg["folder"] = folder
                    save_config(State.cfg)
                    return self._send(200, {"ok": True})
                if p == "/api/open":
                    folder = Path(State.cfg.get("folder", DEFAULT_FOLDER))
                    path = folder / Path(body["file"]).name
                    if path.suffix.lower() != ".cdb" or not path.exists():
                        return self._send(400, {"error": "Fichier introuvable"})
                    State.db = cdb.Database(str(path))
                    State.file = str(path)
                    return self._send(200, {"ok": True})
                if p == "/api/save":
                    if not State.db:
                        return self._send(400, {"error": "Aucun fichier ouvert"})
                    errors = apply_edits(body.get("edits", []), body.get("raiseLimits", True))
                    if errors:
                        return self._send(400, {"error": "\n".join(errors[:20])})
                    return self._send(200, save_db())
                if p == "/api/pending":
                    State.pending = int(body.get("n", 0))
                    return self._send(200, {"ok": True})
                if p == "/api/quit":
                    self._send(200, {"ok": True})
                    threading.Thread(target=self.server.shutdown, daemon=True).start()
                    return
        except Exception as ex:  # remonte l'erreur à l'interface
            return self._send(500, {"error": f"{type(ex).__name__}: {ex}"})
        self._send(404, {"error": "inconnu"})


def already_running():
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=0.5) as s:
            s.sendall(b"GET /api/ping HTTP/1.0\r\n\r\n")
            return b"pcmeditor" in s.recv(1024)
    except OSError:
        return False


def open_window(url):
    """Ouvre l'interface dans une fenêtre à part (Edge ou Chrome), sinon dans le navigateur."""
    if WINDOWS:
        bases = [os.environ.get(v) for v in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA")]
        for exe in ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe"):
            for base in filter(None, bases):
                path = Path(base) / exe
                if path.exists():
                    subprocess.Popen([str(path), f"--app={url}", f"--user-data-dir={SUPPORT / 'window'}",
                                      "--window-size=1500,900", "--no-first-run",
                                      "--no-default-browser-check", "--disable-background-mode"])
                    return
    webbrowser.open(url)


def stop():
    with State.lock:  # laisse finir un enregistrement en cours
        os._exit(0)


def watch_parent(pid):
    """macOS : s'arrête quand l'app native est fermée."""
    while True:
        time.sleep(1.5)
        try:
            os.kill(pid, 0)
        except OSError:
            stop()


def watch_windows():
    """S'arrête 10 s après la dernière fenêtre (ou si aucune ne s'ouvre en 2 min)."""
    start = time.monotonic()
    while True:
        time.sleep(1)
        with State.windows_lock:
            opened, seen = State.windows, State.last_seen
        limit = start + 120 if seen is None else seen + 10
        if not opened and time.monotonic() > limit:
            stop()


class Server(ThreadingHTTPServer):
    # sous Windows, cette option laisserait deux programmes prendre le même port
    allow_reuse_address = not WINDOWS


def main():
    url = f"http://127.0.0.1:{PORT}/"
    page = url + "?app=window"
    if sys.stderr is None:  # lancé sans console (.pyw ou .exe)
        SUPPORT.mkdir(parents=True, exist_ok=True)
        sys.stdout = sys.stderr = open(SUPPORT / "L Editor.log", "a", encoding="utf-8", buffering=1)
    if already_running():
        if "--no-browser" not in sys.argv:
            open_window(page)
        return
    srv = Server(("127.0.0.1", PORT), Handler)
    if "--parent-pid" in sys.argv:
        pid = int(sys.argv[sys.argv.index("--parent-pid") + 1])
        threading.Thread(target=watch_parent, args=(pid,), daemon=True).start()
    if "--no-browser" not in sys.argv:
        threading.Thread(target=watch_windows, daemon=True).start()
        threading.Timer(0.3, open_window, args=(page,)).start()
    print("L Editor sur", url, flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()

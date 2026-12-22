"""Test complet sur une fausse sauvegarde créée de toutes pièces :
ouvrir, modifier, enregistrer, puis vérifier les fichiers et l'arrêt automatique.

    python tests/test_app.py                      teste src/server.py
    python tests/test_app.py "dist/L Editor.exe"  teste le .exe
"""
import json
import os
import re
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import cdb  # noqa: E402


def leaf(type_, raw):
    c = cdb.Chunk(type_)
    c.raw = raw
    return c


def node(type_, children, desc=None):
    c = cdb.Chunk(type_, desc=desc)
    c.children, c.is_array = children, type_ in cdb.ARRAYS
    return c


def column(name, dtype, values):
    parts = [leaf(0x21, struct.pack("<I", dtype)), leaf(0x22, b"")]
    if dtype == cdb.T_STR:
        parts.append(leaf(0x23, b""))
    ch = node(0x20, parts, name.encode())
    col = cdb.Column.__new__(cdb.Column)
    col.chunk, col.name, col.dtype, col.values = ch, name, dtype, values
    col.encode()
    return ch


def fake_save(path):
    cols = [column("IDcyclist", cdb.T_INT, [1, 2]),
            column("gene_sz_lastname", cdb.T_STR, ["Équipier", "Grimpeur"]),
            column("charac_i_mountain", cdb.T_BYTE, [60, 70]),
            column("limit_i_mountain", cdb.T_BYTE, [65, 75])]
    table = node(0x10, [leaf(0x11, struct.pack("<I", 2)), node(0x12, cols)], b"DYN_cyclist")
    db = cdb.Database.__new__(cdb.Database)
    db.root, db.tables = node(0x00, [node(0x01, [table])], b"test"), {}
    path.write_bytes(db.to_bytes())


def main():
    cmd = [str(Path(sys.argv[1]).resolve())] if len(sys.argv) > 1 else [sys.executable, str(ROOT / "src/server.py")]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        saves = tmp / "Sauvegardes é"
        saves.mkdir()
        save = saves / "Partie.cdb"
        fake_save(save)
        original = save.read_bytes()
        for ext in (".cdi", ".bkp"):
            save.with_suffix(ext).write_bytes(b"x")

        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        base = f"http://127.0.0.1:{port}"
        # réglages et copies dans le dossier temporaire, pas chez l'utilisateur ; BROWSER : pas de vraie fenêtre
        env = {**os.environ, "LEDITOR_PORT": str(port), "HOME": str(tmp), "APPDATA": str(tmp),
               "PROGRAMFILES": "", "PROGRAMFILES(X86)": "", "LOCALAPPDATA": str(tmp),
               "BROWSER": f'"{sys.executable}" -c pass %s'}
        proc = subprocess.Popen(cmd, env=env)
        try:
            for _ in range(150):
                try:
                    html = urllib.request.urlopen(base + "/", timeout=2).read().decode("utf-8")
                    break
                except OSError:
                    time.sleep(0.2)
            else:
                raise AssertionError("le serveur n'a pas démarré")
            token = re.search(r'TOKEN = "(\w+)"', html).group(1)

            def api(path, body=None):
                data = None if body is None else json.dumps(body).encode()
                req = urllib.request.Request(base + path, data, {"X-Token": token})
                return json.loads(urllib.request.urlopen(req, timeout=10).read())

            alive = urllib.request.urlopen(base + "/api/alive", timeout=10)
            alive.read(1)
            api("/api/folder", {"folder": str(saves)})
            api("/api/open", {"file": "Partie.cdb"})
            t = api("/api/table?name=DYN_cyclist")
            assert next(c for c in t["columns"] if c["key"] == "gene_sz_lastname")["values"][0] == "Équipier"
            assert save.read_bytes() == original and save.with_suffix(".cdi").exists(), "la lecture a modifié des fichiers"

            def edit(v):
                return {"edits": [{"table": "DYN_cyclist", "col": "charac_i_mountain", "row": 0, "value": v}]}
            try:
                api("/api/save", edit(101))
                raise AssertionError("une stat de 101 aurait dû être refusée")
            except urllib.error.HTTPError as e:
                assert e.code == 400
            assert save.read_bytes() == original

            res = api("/api/save", edit(80))
            tb = cdb.Database(str(save)).tables["DYN_cyclist"]
            assert tb.column("charac_i_mountain").values == [80, 70]
            assert tb.column("limit_i_mountain").values == [80, 75]
            assert [p.name for p in saves.iterdir()] == ["Partie.cdb"], "les .cdi/.bkp devaient être supprimés"
            assert Path(res["backup"]).read_bytes() == original and tmp.resolve() in Path(res["backup"]).resolve().parents

            time.sleep(12)
            assert proc.poll() is None, "arrêt alors que la fenêtre est ouverte"
            alive.close()
            proc.wait(timeout=30)
        finally:
            if proc.poll() is None:
                proc.kill()
    print("Tous les tests sont passés.")


if __name__ == "__main__":
    main()

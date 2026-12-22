"""Crée Releases/L-Editor-Windows.zip à partir du code (Python reste à installer)."""
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
with zipfile.ZipFile(ROOT / "Releases/L-Editor-Windows.zip", "w", zipfile.ZIP_DEFLATED) as z:
    z.write(ROOT / "windows/L Editor.pyw", "L Editor/L Editor.pyw")
    # BOM et fins de ligne Windows, pour le Bloc-notes
    text = (ROOT / "windows/LISEZMOI.txt").read_text(encoding="utf-8")
    z.writestr("L Editor/LISEZMOI.txt", text.replace("\n", "\r\n").encode("utf-8-sig"))
    for name in ("cdb.py", "server.py", "index.html"):
        z.write(ROOT / "src" / name, f"L Editor/src/{name}")

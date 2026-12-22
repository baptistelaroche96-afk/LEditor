"""Lance L Editor sous Windows par double-clic (Python 3 requis, rien d'autre)."""
import runpy
from pathlib import Path

HERE = Path(__file__).resolve().parent
# src/ est à côté de ce fichier dans le .zip, et un dossier plus haut dans le dépôt
SRC = next(d / "src" for d in (HERE, HERE.parent) if (d / "src" / "server.py").exists())
runpy.run_path(str(SRC / "server.py"), run_name="__main__")

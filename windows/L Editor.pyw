"""Lance L Editor sous Windows par double-clic (Python 3 requis, rien d'autre)."""
import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).resolve().parent.parent / "src" / "server.py"), run_name="__main__")

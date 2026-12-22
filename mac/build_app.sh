#!/bin/bash
# Fabrique dist/L Editor.app, autonome (Python est embarqué), et dist/L-Editor-Mac.zip.
# Il faut Anaconda ou Miniconda pour la fabrication, mais pas pour utiliser l'app.
# Autre emplacement : PYTHON=/chemin/vers/python3 bash mac/build_app.sh
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHON="${PYTHON:-/opt/anaconda3/bin/python3}"
APP="dist/L Editor.app"
RES="$APP/Contents/Resources"
PLIST="$APP/Contents/Info.plist"

# bibliothèques d'un binaire qui ne viennent pas de macOS
extern() { otool -L "$1" | tail -n +2 | awk '{print $1}' | grep -v -E '^(/usr/lib/|/System/)' || true; }

[ -x "$PYTHON" ] || { echo "Python introuvable : $PYTHON"; exit 1; }
BIN=$("$PYTHON" -I -c 'import os,sys; print(os.path.realpath(sys.executable))')
PREFIX=$("$PYTHON" -I -c 'import sys; print(sys.base_prefix)')
VER=$("$PYTHON" -I -c 'import sys; print("python%d.%d" % sys.version_info[:2])')
[ -z "$(extern "$BIN")" ] || { echo "Ce Python ne peut pas être embarqué : utiliser Anaconda ou Miniconda."; exit 1; }

mkdir -p dist
rm -rf "$APP" dist/L-Editor-Mac.zip
osacompile -l JavaScript -s -o "$APP" mac/app.js
cp src/cdb.py src/server.py src/index.html "$RES/"
cp mac/icone.icns "$RES/applet.icns"
rm -f "$RES/Assets.car"

# Python embarqué : l'exécutable, la bibliothèque standard et zlib
PY="$RES/python"
mkdir -p "$PY/bin" "$PY/lib/$VER"
cp "$BIN" "$PY/bin/python3"
rsync -a --exclude __pycache__ --exclude site-packages --exclude test --exclude idlelib \
  --exclude tkinter --exclude turtledemo --exclude ensurepip --exclude pydoc_data \
  --exclude 'config-*' --exclude '_sysconfigdata*' "$PREFIX/lib/$VER/" "$PY/lib/$VER/"
cp -L "$PREFIX/lib/libz.1.dylib" "$PY/lib/"
for so in "$PY/lib/$VER"/lib-dynload/*.so; do   # retire les modules qui exigent autre chose
  case "$(extern "$so")" in ""|"@rpath/libz.1.dylib") ;; *) rm "$so" ;; esac
done
rm -f "$PY/lib/$VER"/lib-dynload/_test*.so "$PY/lib/$VER"/lib-dynload/xx*.so
cp mac/LICENCES-python.txt "$PY/"
"$PYTHON" -m compileall -q --invalidation-mode unchecked-hash -s "$PY" "$PY/lib/$VER"

plutil -remove CFBundleIconName "$PLIST" 2>/dev/null || true
plutil -replace CFBundleIdentifier -string local.leditor "$PLIST"
plutil -replace CFBundleName -string "L Editor" "$PLIST"
plutil -replace CFBundleShortVersionString -string 2.3 "$PLIST"
plutil -replace LSMinimumSystemVersion -string 12.1 "$PLIST"
plutil -replace NSAppTransportSecurity -json '{"NSAllowsLocalNetworking":true}' "$PLIST"
xattr -cr "$APP"
codesign --force --deep --sign - "$APP"
ditto -c -k --keepParent "$APP" dist/L-Editor-Mac.zip
echo "OK : $APP et dist/L-Editor-Mac.zip ($(uname -m))"

#!/bin/bash
# Fabrique "L Editor.app" dans dist/ (aucun besoin de Xcode).
set -euo pipefail
cd "$(dirname "$0")/.."
APP="dist/L Editor.app"
RES="$APP/Contents/Resources"
PLIST="$APP/Contents/Info.plist"
mkdir -p dist
rm -rf "$APP"
osacompile -l JavaScript -s -o "$APP" mac/app.js
cp src/cdb.py src/server.py src/index.html "$RES/"
cp mac/icone.icns "$RES/applet.icns"
rm -f "$RES/Assets.car"
plutil -remove CFBundleIconName "$PLIST" 2>/dev/null || true
plutil -replace CFBundleIdentifier -string local.leditor "$PLIST"
plutil -replace CFBundleName -string "L Editor" "$PLIST"
plutil -replace CFBundleShortVersionString -string 2.2 "$PLIST"
plutil -replace NSAppTransportSecurity -json '{"NSAllowsLocalNetworking":true}' "$PLIST"
xattr -cr "$APP"
codesign --force --deep --sign - "$APP"
echo "OK : $APP"

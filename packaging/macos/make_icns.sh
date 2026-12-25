#!/usr/bin/env bash
# usage: make_icns.sh LOGO_PNG OUT.icns      (macOS only: needs sips and iconutil)
set -eu
SET="$(mktemp -d)/PyIDE.iconset"
mkdir -p "$SET"
for n in 16 32 64 128; do sips -z "$n" "$n" "$1" --out "$SET/icon_${n}x${n}.png" >/dev/null; done
cp "$SET/icon_32x32.png" "$SET/icon_16x16@2x.png"
cp "$SET/icon_64x64.png" "$SET/icon_32x32@2x.png"
rm "$SET/icon_64x64.png"
iconutil -c icns "$SET" -o "$2"

#!/usr/bin/env bash
# Builds a .deb from a PyInstaller "onedir" folder.
# usage: build_deb.sh DIST_DIR VERSION ICON_PNG OUT_DIR [ARCH]
set -eu
DIST="$1"; VER="${2#v}"; ICON="$3"; OUT="$4"; ARCH="${5:-amd64}"
# Debian versions must start with a digit
case "$VER" in [0-9]*) ;; *) VER="0.0.0~$VER" ;; esac
VER="${VER//-/~}"
ROOT="$(mktemp -d)/pyide_${VER}_${ARCH}"
install -d "$ROOT/DEBIAN" "$ROOT/opt/pyide" "$ROOT/usr/bin" "$ROOT/usr/share/applications" \
           "$ROOT/usr/share/icons/hicolor/128x128/apps"
cp -a "$DIST/." "$ROOT/opt/pyide/"
ln -s /opt/pyide/PyIDE "$ROOT/usr/bin/pyide"
cp "$ICON" "$ROOT/usr/share/icons/hicolor/128x128/apps/pyide.png"
cat > "$ROOT/usr/share/applications/pyide.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=PyIDE
GenericName=Python IDE
Comment=A friendly, light Python editor that explains errors
Exec=/usr/bin/pyide %F
Icon=pyide
Terminal=false
Categories=Development;IDE;
MimeType=text/x-python;
StartupNotify=true
DESKTOP
SIZE="$(du -sk "$ROOT" | cut -f1)"
cat > "$ROOT/DEBIAN/control" <<CONTROL
Package: pyide
Version: $VER
Section: devel
Priority: optional
Architecture: $ARCH
Installed-Size: $SIZE
Depends: python3 (>= 3.8)
Recommends: python3-tk, python3-pip, python3-venv
Maintainer: PyIDE <noreply@users.noreply.github.com>
Description: A friendly, light Python IDE
 PyIDE explains Python errors in plain words, checks your code while you type,
 and can run it step by step or with a debugger.
CONTROL
mkdir -p "$OUT"
dpkg-deb --build --root-owner-group "$ROOT" "$OUT/PyIDE-${VER//\~/-}-linux-$ARCH.deb" >/dev/null
ls -1 "$OUT"/*.deb

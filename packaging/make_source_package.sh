#!/usr/bin/env bash
# Builds PyIDE-<version>-source.tar.gz (the Linux/macOS "run install.sh" package).
# usage: make_source_package.sh VERSION OUT_DIR      (run from the repository root; pyide.py should be stamped)
set -eu
VER="${1#v}"; OUT="$2"
D="$(mktemp -d)/PyIDE-$VER"
mkdir -p "$D/assets" "$OUT"
cp pyide.py install.sh uninstall.sh README.md LICENSE THEMES.md "$D/"
cp assets/logo_128.png "$D/assets/"
chmod +x "$D/install.sh" "$D/uninstall.sh"
tar -C "$(dirname "$D")" -czf "$OUT/PyIDE-$VER-source.tar.gz" "PyIDE-$VER"
ls -1 "$OUT"/PyIDE-"$VER"-source.tar.gz

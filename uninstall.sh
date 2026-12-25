#!/usr/bin/env bash
# Removes PyIDE that was installed with install.sh.
#   ./uninstall.sh           remove the program
#   ./uninstall.sh --purge   also delete your settings, themes and snippets
set -eu
OS="${PYIDE_OS:-$(uname -s)}"
APP_DIR="${PYIDE_PREFIX:-$HOME/.local/share/pyide}"
BIN_DIR="${PYIDE_BIN:-$HOME/.local/bin}"
PURGE=0
for a in "$@"; do
  case "$a" in
    --purge) PURGE=1 ;;
    -h|--help) sed -n '2,4p' "$0"; exit 0 ;;
  esac
done
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
rm -rf "$APP_DIR"
rm -f "$BIN_DIR/pyide" "$DATA/applications/pyide.desktop" "$DATA/icons/hicolor/128x128/apps/pyide.png"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$DATA/applications" >/dev/null 2>&1 || true
[ "$OS" = Darwin ] && rm -rf "${PYIDE_APP:-$HOME/Applications/PyIDE.app}"
if [ "$PURGE" = 1 ]; then
  rm -rf "${XDG_CONFIG_HOME:-$HOME/.config}/PyIDE" "$HOME/Library/Application Support/PyIDE"
  echo "Settings removed."
fi
echo "PyIDE was removed."

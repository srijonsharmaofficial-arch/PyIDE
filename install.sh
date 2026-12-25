#!/usr/bin/env bash
# PyIDE installer for Linux and macOS. No administrator password is needed
# (unless you let it install Python's tkinter with your package manager).
#
#   ./install.sh            install for the current user
#   ./install.sh --yes      answer "yes" to every question
#   ./uninstall.sh          remove it again
set -eu

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OS="${PYIDE_OS:-$(uname -s)}"
APP_DIR="${PYIDE_PREFIX:-$HOME/.local/share/pyide}"
BIN_DIR="${PYIDE_BIN:-$HOME/.local/bin}"
YES=0

for a in "$@"; do
  case "$a" in
    -y|--yes) YES=1 ;;
    -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
    *) echo "Unknown option: $a"; exit 2 ;;
  esac
done

say() { printf '%s\n' "$*"; }
die() { printf '\nError: %s\n' "$*" >&2; exit 1; }
ask() {
  [ "$YES" = 1 ] && return 0
  printf '%s [Y/n] ' "$1"
  read -r reply || reply=n
  case "$reply" in ""|y|Y|yes|Yes) return 0 ;; *) return 1 ;; esac
}

[ -f "$HERE/pyide.py" ] || die "pyide.py was not found next to install.sh. Run this script from the unpacked PyIDE folder."
case "$OS" in Linux|Darwin) ;; *) die "This installer is for Linux and macOS. On Windows use the PyIDE-Setup .exe from the Releases page." ;; esac

# ---- find a Python 3.8 or newer
usable() {
  "$1" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1
}
find_python() {
  local c p
  for c in "${PYIDE_PYTHON:-}" python3 python /opt/homebrew/bin/python3 /usr/local/bin/python3; do
    [ -n "$c" ] || continue
    p="$(command -v "$c" 2>/dev/null)" || continue
    # Apple's /usr/bin/python3 is only a stub until the developer tools are installed.
    if [ "$OS" = Darwin ] && [ "$p" = /usr/bin/python3 ] && ! xcode-select -p >/dev/null 2>&1; then continue; fi
    if usable "$p"; then printf '%s' "$p"; return 0; fi
  done
  return 1
}

PY="$(find_python)" || {
  if [ "$OS" = Darwin ]; then
    die "Python 3.8 or newer was not found. Install it from https://www.python.org/downloads/ (or with 'brew install python-tk') and run this again."
  fi
  die "Python 3.8 or newer was not found. Install it first, for example:  sudo apt install python3 python3-tk   (Debian, Ubuntu)  /  sudo dnf install python3 python3-tkinter   (Fedora)"
}
say "Using Python: $PY"

# ---- tkinter (the window toolkit) is a separate package on many systems
has_tk() { [ "${PYIDE_SKIP_TK_CHECK:-0}" = 1 ] || "$PY" -c 'import tkinter' >/dev/null 2>&1; }
if ! has_tk; then
  say "Python is installed, but tkinter (needed for the PyIDE window) is missing."
  cmd=""
  if [ "$OS" = Darwin ]; then
    command -v brew >/dev/null 2>&1 && cmd="brew install python-tk"
  elif command -v apt-get >/dev/null 2>&1; then cmd="sudo apt-get install -y python3-tk"
  elif command -v dnf >/dev/null 2>&1; then cmd="sudo dnf install -y python3-tkinter"
  elif command -v pacman >/dev/null 2>&1; then cmd="sudo pacman -S --noconfirm tk"
  elif command -v zypper >/dev/null 2>&1; then cmd="sudo zypper install -y python3-tk"
  fi
  if [ -n "$cmd" ] && ask "Install it now with:  $cmd ?"; then
    $cmd || true
  fi
  has_tk || die "tkinter is still missing. Install it (Debian/Ubuntu: python3-tk, Fedora: python3-tkinter, Arch: tk, macOS: the python.org installer) and run this again."
fi

# ---- copy the program
mkdir -p "$APP_DIR" "$BIN_DIR"
cp "$HERE/pyide.py" "$APP_DIR/pyide.py"
ICON_SRC=""
for f in "$HERE/assets/logo_128.png" "$HERE/logo_128.png"; do [ -f "$f" ] && ICON_SRC="$f" && break; done
[ -n "$ICON_SRC" ] && cp "$ICON_SRC" "$APP_DIR/logo_128.png"

LAUNCHER="$BIN_DIR/pyide"
{
  printf '#!/usr/bin/env bash\n'
  printf 'exec %q %q "$@"\n' "$PY" "$APP_DIR/pyide.py"
} > "$LAUNCHER"
chmod +x "$LAUNCHER"

if [ "$OS" = Linux ]; then
  # ---- application menu entry
  APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
  ICONS="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/128x128/apps"
  mkdir -p "$APPS" "$ICONS"
  [ -n "$ICON_SRC" ] && cp "$ICON_SRC" "$ICONS/pyide.png"
  cat > "$APPS/pyide.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=PyIDE
GenericName=Python IDE
Comment=A friendly, light Python editor that explains errors
Exec="$LAUNCHER" %F
Icon=pyide
Terminal=false
Categories=Development;IDE;
MimeType=text/x-python;
StartupNotify=true
DESKTOP
  command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS" >/dev/null 2>&1 || true
  command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q -t "${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor" >/dev/null 2>&1 || true
else
  # ---- a PyIDE.app in ~/Applications
  APP="${PYIDE_APP:-$HOME/Applications/PyIDE.app}"
  VERSION="$(sed -n 's/^APP_VERSION = "\(.*\)".*/\1/p' "$HERE/pyide.py" | head -1)"
  rm -rf "$APP"
  mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
  {
    printf '#!/bin/bash\n'
    printf 'exec %q %q "$@"\n' "$PY" "$APP_DIR/pyide.py"
  } > "$APP/Contents/MacOS/PyIDE"
  chmod +x "$APP/Contents/MacOS/PyIDE"
  cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>PyIDE</string>
  <key>CFBundleDisplayName</key><string>PyIDE</string>
  <key>CFBundleIdentifier</key><string>io.github.pyide</string>
  <key>CFBundleExecutable</key><string>PyIDE</string>
  <key>CFBundleIconFile</key><string>PyIDE</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>${VERSION:-1.0}</string>
  <key>CFBundleVersion</key><string>${VERSION:-1.0}</string>
  <key>LSMinimumSystemVersion</key><string>10.13</string>
  <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
PLIST
  if [ -n "$ICON_SRC" ] && command -v sips >/dev/null 2>&1 && command -v iconutil >/dev/null 2>&1; then
    SET="$(mktemp -d)/PyIDE.iconset"
    mkdir -p "$SET"
    for n in 16 32 64 128; do sips -z "$n" "$n" "$ICON_SRC" --out "$SET/icon_${n}x${n}.png" >/dev/null 2>&1 || true; done
    cp "$SET/icon_32x32.png" "$SET/icon_16x16@2x.png" 2>/dev/null || true
    cp "$SET/icon_64x64.png" "$SET/icon_32x32@2x.png" 2>/dev/null || true
    rm -f "$SET/icon_64x64.png"
    iconutil -c icns "$SET" -o "$APP/Contents/Resources/PyIDE.icns" >/dev/null 2>&1 || true
  fi
  say "Created $APP"
fi

say ""
say "PyIDE is installed."
if [ "$OS" = Linux ]; then
  say "Start it from your applications menu, or run:  pyide"
else
  say "Open it from  ~/Applications/PyIDE.app  (drag it to the Dock if you like), or run:  pyide"
fi
case ":$PATH:" in *":$BIN_DIR:"*) ;; *) say "Note: $BIN_DIR is not in your PATH, so the 'pyide' command needs the full path." ;; esac

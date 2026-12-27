#!/bin/sh
# Installs elo_combo for the current user (KDE Plasma 6, Wayland).
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"

# ---- update from hyperglide-linux, the name before the rename ----
OLD=org.hyperglide.Linux
old_runs() { busctl --user status "$OLD" >/dev/null 2>&1; }
if old_runs; then
  echo "Closing the running hyperglide-linux"
  busctl --user call "$OLD" /Bridge "$OLD.Bridge" command s quit >/dev/null 2>&1 || true
  n=0
  while old_runs && [ "$n" -lt 10 ]; do sleep 1; n=$((n + 1)); done
  if old_runs; then echo "hyperglide-linux is still running. Quit it and run install.sh again." >&2; exit 1; fi
fi
move_old() {  # never over existing data
  [ -e "$1" ] || return 0
  if [ -e "$2" ]; then echo "Not moved, because $2 exists: $1"; return 0; fi
  mkdir -p "$(dirname "$2")"
  mv "$1" "$2"
  echo "Moved $1 to $2"
}
move_old "$HOME/.config/hyperglide-linux" "$HOME/.config/elo_combo"
move_old "$HOME/.local/share/hyperglide-linux" "$HOME/.local/share/elo_combo"
move_old "$HOME/.local/state/hyperglide-linux-usage.json" "$HOME/.local/state/elo_combo-usage.json"
# the agent's folder, unless the user chose another one; the same rule as root() in workspace.py
if ! grep -Eqs '"files_dir": *"[^"]' "$HOME/.config/elo_combo/config.json"; then
  DOCS="$(xdg-user-dir DOCUMENTS 2>/dev/null || true)"
  FILES="${DOCS:-$HOME}/elo_combo"
  if [ -d "$FILES-files" ] || [ -e "$FILES/.git" ]; then FILES="$FILES-files"; fi
  move_old "${DOCS:-$HOME}/Hyperglide" "$FILES"
fi
# the old copy of the interpreter may take pictures of windows, so it must not stay
rm -f "$HOME/.local/share/hyperglide-linux/bin/hyperglide-capture" "$HOME/.local/share/elo_combo/bin/hyperglide-capture" \
  "$HOME/.local/share/applications/hyperglide-capture.desktop" "$HOME/.local/share/applications/hyperglide-linux.desktop" \
  "$HOME/.config/autostart/hyperglide-linux.desktop"
if [ -L "$HOME/.local/bin/hyperglide-linux" ]; then rm -f "$HOME/.local/bin/hyperglide-linux"; fi
for a in toggle voice pause claude; do
  busctl --user call org.kde.kglobalaccel /kglobalaccel org.kde.KGlobalAccel unregister ss hyperglide-linux "$a" >/dev/null 2>&1 || true
done

mkdir -p "$HOME/.local/bin" "$HOME/.local/share/applications" "$HOME/.config/autostart"
ln -sf "$HERE/bin/elo_combo" "$HOME/.local/bin/elo_combo"

for dep in python3 ydotool ydotoold spectacle wl-copy busctl gtk-launch gio xdg-settings pw-record setpriv; do
  command -v "$dep" >/dev/null 2>&1 || echo "Missing: $dep"
done
command -v qdbus6 >/dev/null 2>&1 || command -v qdbus-qt6 >/dev/null 2>&1 || echo "Missing: qdbus6"
command -v claude >/dev/null 2>&1 || command -v codex >/dev/null 2>&1 || command -v ollama >/dev/null 2>&1 \
  || echo "Missing: a model. Install the Claude Code CLI (claude), Codex or Ollama"
python3 -c 'import evdev' 2>/dev/null || echo "Missing: python3-evdev"
python3 -c 'import PyQt6.QtDBus, gi; gi.require_version("Atspi","2.0")' 2>/dev/null \
  || echo "Missing: python3-pyqt6 / gir1.2-atspi-2.0"

cat > "$HOME/.local/share/applications/elo_combo.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=elo_combo
Comment=AI that operates your desktop (KDE Plasma)
Exec=$HOME/.local/bin/elo_combo show
Icon=input-mouse
Terminal=false
Categories=Utility;
DESK

# an entry switched off in the settings stays off
grep -qs '^Hidden=true' "$HOME/.config/autostart/elo_combo.desktop" || cat > "$HOME/.config/autostart/elo_combo.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=elo_combo
Exec=$HOME/.local/bin/elo_combo run
Icon=input-mouse
Terminal=false
X-KDE-autostart-phase=2
DESK

# KWin gives pictures of a single window only to programs with this entry. The copy of the interpreter keeps the
# permission away from other Python scripts. Run install.sh again after a Python upgrade.
mkdir -p "$HOME/.local/share/elo_combo/bin"
command -v python3 >/dev/null 2>&1 && cp -f "$(readlink -f "$(command -v python3)")" "$HOME/.local/share/elo_combo/bin/elo_combo-capture"
cat > "$HOME/.local/share/applications/elo_combo-capture.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=elo_combo window capture
Exec=$HOME/.local/share/elo_combo/bin/elo_combo-capture
NoDisplay=true
X-KDE-DBUS-Restricted-Interfaces=org.kde.KWin.ScreenShot2
DESK
command -v kbuildsycoca6 >/dev/null 2>&1 && kbuildsycoca6 >/dev/null 2>&1 || true

# ydotoold must run for synthetic input
systemctl --user enable --now ydotool.service >/dev/null 2>&1 || true
echo "Installed. Start: elo_combo  (shortcut Ctrl+Alt+H)"

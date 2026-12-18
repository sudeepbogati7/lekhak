#!/bin/bash
# Lekhak installer and first-run setup. Safe to run again: every step checks before it changes anything.
#   ./install.sh            full setup (asks for your password once, to allow typed ?triggers)
#   ./install.sh --no-auto  skip typed ?triggers (no keyboard access, hotkey only)
set -euo pipefail

src="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
config="${XDG_CONFIG_HOME:-$HOME/.config}"
dest="$config/omarchy/plugins/sodeep.lekhak"
auto=1
[[ "${1:-}" == "--no-auto" ]] && auto=0

step() { printf '\033[1m• %s\033[0m\n' "$*"; }
need() { command -v "$1" >/dev/null 2>&1 || { echo "Missing $1 — install it first ($2)."; exit 1; }; }

need python3 "sudo pacman -S python"
need wl-copy "sudo pacman -S wl-clipboard"
need wtype "sudo pacman -S wtype"
need rsync "sudo pacman -S rsync"
command -v secret-tool >/dev/null 2>&1 || echo "  (secret-tool not found: API keys can't be saved; install libsecret. Claude Code/Codex still work.)"

# 1. Plugin files. The shell refuses symlinked plugin folders, so copy. Skipped when this script runs from the
#    plugin folder itself (installed with `omarchy plugin add`).
mkdir -p "$dest"
if [[ "$src" -ef "$dest" ]]; then
  step "Using the plugin already in $dest"
else
step "Copying plugin to $dest"
rsync -a --delete --exclude='__pycache__/' \
  --include='/manifest.json' --include='/*.qml' --include='/README.md' --include='/LICENSE' \
  --include='/bin/***' --include='/i18n/***' --include='/ui/***' --include='/lekhak/***' \
  --exclude='*' \
  "$src/" "$dest/"
fi
chmod +x "$dest/bin/lekhak"

# Copied installs are refreshed by re-running this; keep the listener on the new code.
systemctl --user try-restart lekhak-listen.service >/dev/null 2>&1 || true

# 2. Enable it and put it on the bar (only if the shell is running and it isn't there yet).
if command -v omarchy-shell >/dev/null 2>&1 && omarchy-shell shell ping >/dev/null 2>&1; then
  omarchy-shell shell rescanPlugins >/dev/null 2>&1 || true
  if ! omarchy-shell shell listPlugins 2>/dev/null | grep -q '"id":"sodeep.lekhak"[^}]*"enabled":true'; then
    step "Enabling the Lekhak plugin"
    omarchy-shell shell setPluginEnabled sodeep.lekhak true >/dev/null 2>&1 || true
  fi
  if ! grep -q '"sodeep.lekhak"' "$config/omarchy/shell.json" 2>/dev/null; then
    step "Adding Lekhak to the bar"
    omarchy bar put sodeep.lekhak --section right >/dev/null 2>&1 || true
  fi
else
  echo "  (Omarchy shell not running: enable Lekhak later with 'omarchy bar put sodeep.lekhak --section right'.)"
fi

# 3. Hotkey Super+Alt+W (added once).
bindings="$config/hypr/bindings.lua"
if [[ -f "$bindings" ]] && ! grep -q 'sodeep.lekhak/bin/lekhak trigger' "$bindings"; then
  step "Adding the Super+Alt+W hotkey to $bindings"
  cat >> "$bindings" <<'LUA'

-- Lekhak: AI writing help. Select text (or click into a field), press the keys, pick a template.
o.bind("SUPER + ALT + W", "Lekhak: rewrite text with AI", os.getenv("HOME") .. "/.config/omarchy/plugins/sodeep.lekhak/bin/lekhak trigger")
LUA
  hyprctl reload >/dev/null 2>&1 || true
fi

# 4. Typed ?triggers: keyboard access (input group) + background listener service.
unit_dir="$config/systemd/user"
if [[ $auto == 1 ]]; then
  if ! getent group input | cut -d: -f4 | tr ',' '\n' | grep -qx "$USER"; then
    step "Allowing Lekhak to see typed ?triggers (adds $USER to the 'input' group; asks for your password)"
    echo "  Note: programs running as $USER can then read the keyboard. Lekhak keeps only the last ~200"
    echo "  typed characters in memory and never stores them. Re-run with --no-auto to skip this."
    sudo usermod -aG input "$USER"
  fi
  step "Starting the typed-trigger listener"
  mkdir -p "$unit_dir"
  cp "$src/systemd/lekhak-listen.service" "$unit_dir/"
  systemctl --user daemon-reload
  systemctl --user enable lekhak-listen.service >/dev/null 2>&1 || true
  systemctl --user restart lekhak-listen.service || true
  sleep 2
  if "$dest/bin/lekhak" status 2>/dev/null | grep -q '"running": true'; then
    echo "  Listening: type ?fix at the end of any text."
  else
    echo "  Listener not running yet; check: systemctl --user status lekhak-listen"
  fi
else
  systemctl --user disable --now lekhak-listen.service >/dev/null 2>&1 || true
fi

# 5. Provider check.
step "AI providers found"
"$dest/bin/lekhak" detect 2>/dev/null | python3 -c '
import json, sys
for p in json.load(sys.stdin)["providers"]:
    if p["kind"] == "cli":
        state = "not installed" if not p["installed"] else ("signed in" if p["signedIn"] else "installed, sign-in needed" if p["signedIn"] is False else "installed")
        print("  %-12s %s" % (p["name"], state))
' || true
echo "  (Add Gemini/Groq/OpenAI/OpenRouter keys from the bar icon → Providers.)"
echo "Done. Try it: type 'i has a apple ?fix' in any text box."

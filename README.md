# Lekhak (लेखक)

AI writing help in any app on Omarchy. Type `?fix` (or `?formal`, `?prompt`, …) at the end of what you
wrote, anywhere — or select text, press **Super + Alt + W** and pick what to do. The result replaces your text in place —
Ctrl+Z brings the original back, and your clipboard is restored afterwards.

Inspired by [Inkwell](https://github.com/devrahulbanjara/inkwell) for macOS/Windows.

## Type ?fix anywhere (automatic)

Type your text, then `?fix` (or `?formal`, `?short`, …) at the end — in any app, website or terminal.
Lekhak notices the trigger, selects the text before it, and replaces it with the fixed version.

Setup is part of `./install.sh`: on a new machine it asks for your password once to add you to the
`input` group (keyboard read access) and starts the `lekhak-listen` service right away, no logout needed.
Use `./install.sh --no-auto` to skip this and keep only the hotkey.

Trade-off: anything running as your user can then read the keyboard. Lekhak keeps only the last ~200
typed characters in memory, never writes them anywhere, and forgets them on Enter, Tab, Esc, arrows or a click.
Turn it off from the dashboard (“Fix as I type”) or with `systemctl --user disable --now lekhak-listen`.

- Apps & websites: fixes everything before the cursor in that box (or just the current line in a huge document).
- Terminals: fixes what you typed since the last Enter (newlines are flattened so nothing runs).
- A floating pill (like Inkwell's) shows progress: a rainbow ring spins while the AI works, then it turns green
  with a check as the text is replaced, or orange/red with a short reason. It never takes focus.
- Keep typing or click elsewhere while it works and the result goes to the clipboard instead.
- Assumes a US keyboard layout for spotting triggers.

## Use it with the hotkey

| You do | Lekhak does |
|---|---|
| Select text → Super+Alt+W → pick a template | Rewrites the selection |
| Click in a field → Super+Alt+W | Works on the whole field |
| End your text with `?fix`, `?formal`… → Super+Alt+W | Skips the picker |
| In a terminal: select text → Super+Alt+W | Copies the result (terminals can't be edited in place) |

Templates: `?fix` `?rewrite` `?formal` `?casual` `?short` `?bullets` `?ask` `?reply` `?explain` `?en` `?prompt` (turns a rough request into a clear prompt for ChatGPT, Claude, Codex…).
Edit, disable or add your own from the bar card → Templates.

Turn on **Preview before replacing** on the dashboard to see the result first (Enter replace,
C copy, R retry).

## Providers

| Provider | Needs |
|---|---|
| Claude Code | `claude` CLI signed in (detected automatically) |
| Codex | `codex` CLI signed in (detected automatically) |
| Gemini CLI | `gemini` CLI (detected if installed) |
| Gemini, Groq, OpenAI, OpenRouter | An API key, pasted in the Providers page |

Keys are stored in your desktop keyring (`secret-tool`), never in config files. When a key or
model hits a rate limit Lekhak rests it until it resets and moves to the next key, model, then
provider, and tells you which limit was hit.

## Safety

- No keystroke logging: Lekhak only acts when you press the hotkey.
- Terminals never receive Ctrl+C; only the selection is read.
- If you switch windows while the AI is working, the result is copied instead of pasted.
- Model output is always displayed as plain text.
- Don't use the hotkey inside VS Code's built-in terminal: it can't be told apart from the editor, so Lekhak would press Ctrl+C there.
- Codex runs read-only in an empty folder with its apps and browser turned off, but it can still read files. Prefer Claude Code or an API key for text from untrusted web pages.
- `~/.local/state/lekhak/lekhak.log` records events (never your text).

## Install

**As an Omarchy plugin** (from git):

```bash
omarchy plugin add https://github.com/sudeepbogati7/lekhak.git --enable
~/.config/omarchy/plugins/sodeep.lekhak/install.sh   # hotkey + ?trigger listener (asks for your password once)
```

Update later with `omarchy plugin update sodeep.lekhak`.

**From the AUR:**

```bash
paru -S lekhak      # or: yay -S lekhak
lekhak-setup        # run as your user; again after each upgrade
```

**From a clone:**

```bash
git clone https://github.com/sudeepbogati7/lekhak.git && cd lekhak
./install.sh            # plugin, bar icon, Super+Alt+W, ?trigger listener
./install.sh --no-auto  # same, without the keyboard listener (hotkey only)
```

Needs: Omarchy (Hyprland), Python 3.10+, `wl-clipboard`, `wtype`, `rsync`; `libsecret` to save API keys.
At least one AI: Claude Code or Codex signed in, or a Gemini/Groq/OpenAI/OpenRouter key added under Providers.

## Develop

```bash
python3 -m unittest discover -s tests -t .
```

Hotkey line (in `~/.config/hypr/bindings.lua`):

```lua
o.bind("SUPER + ALT + W", "Lekhak: rewrite text with AI", os.getenv("HOME") .. "/.config/omarchy/plugins/sodeep.lekhak/bin/lekhak trigger")
```

CLI: `lekhak status | detect | stats --days 7 | history | run <trigger> | test [provider] | keys add|remove|toggle | config get|set`.
IPC: `omarchy-shell sodeep.lekhak toggle|providers|templates`.

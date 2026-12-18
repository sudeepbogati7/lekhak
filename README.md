# Lekhak (लेखक)

**AI writing help everywhere on Omarchy.** Type `?fix` at the end of what you wrote (in Discord, a browser,
VS Code, Slack, a terminal, anywhere) and Lekhak fixes it in place a couple of seconds later.

```
i has went too the market yesterday ?fix      →   I went to the market yesterday.
can u send me the report by tmrw ?formal      →   Could you please send me the report by tomorrow?
make a todo app with login and dark mode ?prompt
   →   Build a to-do list web app with user login (email and password) and a dark mode toggle. …
```

No copy-pasting into a chat window, no switching apps, no new account: it uses the AI you already have
(a Claude Code or Codex subscription) or a free Gemini or Groq key.

*Lekhak* means "writer" in Nepali. Inspired by [Inkwell](https://github.com/devrahulbanjara/inkwell) for macOS and Windows.

---

## Why it's useful

- **Fix as you type.** Typos, grammar and punctuation fixed without leaving the box you're typing in.
- **Change the tone with one word.** Make a rushed message formal, a stiff one casual, a long one short.
- **Better AI prompts.** `?prompt` turns a vague request into a clear, structured prompt for ChatGPT, Claude or Codex.
- **Reply and explain.** Get a reply to a message, or a plain-language explanation, written under it.
- **Translate.** `?en` turns any language into natural English.
- **Uses what you already pay for.** Claude Code and Codex sign-ins are detected automatically; API keys are optional.
- **Never stuck on limits.** Add several keys and models; when one hits its limit Lekhak moves to the next.
- **Safe by default.** Ctrl+Z undoes any change, your clipboard is put back, and nothing you type is stored.

## Quick start

```bash
omarchy plugin add https://github.com/sudeepbogati7/lekhak.git --enable
~/.config/omarchy/plugins/sodeep.lekhak/install.sh
```

The second command asks for your password once (see [Privacy and safety](#privacy-and-safety)), adds the
**Super + Alt + W** hotkey and starts the `?trigger` listener. Then, in any text box:

1. Type `i has a apple ?fix`
2. Wait about 2–3 seconds
3. It becomes `I have an apple.`

A small pill at the top of the screen shows progress: a rainbow ring spins while the AI works, then it turns
**green** with a check when your text is replaced, or **orange/red** with a short reason if something went wrong.

Other ways to install are under [Install](#install).

---

## How to use it

### 1. Type a trigger (the fastest way)

Write your text, then a space and a trigger at the end, like `?fix`. There's nothing else to press.

| Trigger | What it does | Example |
|---|---|---|
| `?fix` | Fixes spelling, grammar and punctuation; keeps your words | `their going to be late ?fix` → `They're going to be late.` |
| `?rewrite` | Rewrites it more clearly, same meaning and tone | |
| `?formal` | Polite, professional tone | `need the files asap ?formal` → `Could you please send the files as soon as possible?` |
| `?casual` | Relaxed, friendly tone | |
| `?short` | Shorter, keeps everything important | |
| `?bullets` | Turns it into a bulleted list | |
| `?ask` | Answers the question or does what it asks, in place | `capital of australia ?ask` → `Canberra` |
| `?reply` | Writes a reply to the text, **added below** it | |
| `?explain` | Explains it simply, **added below** it | |
| `?en` | Translates to English | `मलाई भोक लाग्यो ?en` → `I'm hungry.` |
| `?prompt` | Turns a rough request into a clear AI prompt | see the example at the top |

#### Say exactly what you want: `?(…)`

Put your own instruction in brackets instead of a trigger word:

```
the server is down again and nobody knows why ?(make it sound like a pirate)
   →   Arr, the server be down again, and not a soul aboard knows why!

hey are you free for the meeting tomorrow at 3? ?reply(say I'm busy until 5 but can do 5:30)
   →   (added below) Hey! I'm busy until 5 tomorrow, so 3 won't work for me, but I can do 5:30 if that works for you.
```

- `?(instruction)` does anything you write to the text before it. It replaces the text, unless the instruction
  starts with *reply*, *respond* or *answer*: then the result is added below, so the original message stays.
- `?trigger(extra)` runs a template with your extra wish added, like `?formal(sign it Sudeep)` or
  `?short(keep the dates)`.
- It runs as soon as you type the closing `)`. Instructions can be up to 300 characters, on one line.
- Plain triggers like `?fix` wait half a second after you stop typing, so typing `(` right after one turns it
  into `?fix(…)` instead.
- Made a typo? Fix it with Backspace, Ctrl+Backspace or the arrow keys, then go back to the end (End or →) or
  type a space after the `)`: it runs then. Changing a trigger with Backspace (`?fix` → `?formal`) works too.
- If it ever doesn't run (say you clicked inside the text to fix something), press **Super + Alt + W**: text
  ending in `?(…)` is picked up from the box itself.

Pasted text works too: paste a line (Super + V, Ctrl + V, Ctrl + Shift + V, or pick it from the clipboard
manager with Super + Ctrl + V), then type ` ?fix` after it, or paste a line that already ends in `?fix`.

Where it works and what it replaces:

- **Apps and websites:** everything before the cursor in that box (in a very long document, just the current line).
- **Terminals:** what you typed since the last Enter. The result goes back on one line, so nothing runs by accident.
- **Kept typing or switched windows while it worked?** It switches back to the right window, replaces the
  fixed part and keeps the words you added afterwards.

Undo with **Ctrl+Z**, like any paste.

### 2. Use the hotkey (for text you select)

| You do | Lekhak does |
|---|---|
| Select text → **Super + Alt + W** → pick a template | Rewrites just the selection |
| Click into a box with text → **Super + Alt + W** | Works on the whole box |
| End your text with `?formal` → **Super + Alt + W** | Runs that template straight away |
| Select text in a terminal → **Super + Alt + W** | Copies the result (terminal output can't be edited) |

In the picker: **1–9** pick a template, type to filter, **↑ ↓** then **Enter** to choose, **Esc** to cancel.
If what you type matches no template, **Enter** uses it as your own instruction ("translate to Nepali",
"make it a haiku"…). Text ending in `?(…)` or `?trigger(…)` also works with the hotkey.

**Preview before replacing** (a switch on the dashboard) shows the result first:
**Enter** replace, **C** copy, **R** try again, **Esc** cancel.

### 3. The bar icon and dashboard

The pen icon in the bar opens Lekhak's dashboard. **Right-click** it to pause or resume Lekhak.

- **Dashboard:** runs, words processed, tokens used, AI time, daily activity, your top templates and recent
  results (click one to copy it again), for the last 7 days, 30 days or all time. Switches for
  *Fix as I type* and *Preview before replacing*.
- **Providers:** choose which AI to use, add API keys, order the models, send a test.
- **Templates:** edit, switch off, delete or add your own.

---

## Setting up an AI

Lekhak needs at least one of these. You can set up several; it falls back between them.

| Provider | Cost | Setup |
|---|---|---|
| **Claude Code** | Your Claude subscription | Install it, run `claude` once and sign in. Detected automatically. |
| **Codex** | Your ChatGPT subscription | Install it and run `codex login`. Detected automatically. |
| **Gemini CLI** | Free tier | Install the `gemini` CLI and sign in. Detected automatically. |
| **Gemini API** | Free tier | Get a key at <https://aistudio.google.com/apikey>, then Providers → Gemini → Add key |
| **Groq** | Free tier, very fast | Get a key at <https://console.groq.com/keys>, then Providers → Groq → Add key |
| **OpenRouter** | Free and paid models | Get a key at <https://openrouter.ai/keys>, then Providers → OpenRouter → Add key |
| **OpenAI** | Pay as you go | Get a key at <https://platform.openai.com/api-keys>, then Providers → OpenAI → Add key |

- **Keys stay in your desktop keyring** (GNOME Keyring through `secret-tool`), never in a plain file.
- **Several keys per provider:** add more than one and Lekhak switches when a key hits its limit.
- **Models in order:** model #1 is used first and the rest are fallbacks. Add any model id the provider offers.
- **Limits are explained:** when a limit is reached Lekhak rests that key or model until it resets, moves on to
  the next key, model, then provider, and tells you which limit was hit and when it resets.

---

## Your own templates

Open the bar icon → **Templates** → **New template**, then give it:

- a **label** shown in the picker, for example *Customer reply*;
- a **trigger** word, for example `support`, so typing `?support` runs it;
- an **instruction**, for example *Rewrite the text as a warm, helpful reply from a support agent*;
- **Replace text** or **Insert below**.

Built-in templates can be edited or switched off the same way.

---

## Privacy and safety

**What the setup asks for.** To notice `?fix` while you type, Lekhak reads the keyboard directly, because Wayland
doesn't let apps watch typing. The installer adds you to the `input` group for that, which asks for your password
once. Being in that group lets any program running as you read the keyboard, not just Lekhak. If you'd rather
not, install with `--no-auto` and use only the hotkey.

**What Lekhak keeps.**
- Only the text you've just typed or pasted into the current line (up to 4,000 characters), in memory, to spot
  a trigger. When you paste, Lekhak reads the clipboard at that moment so pasted text counts too. It's cleared on
  Enter, Tab, Esc, Up/Down, Home or a click, and never written anywhere.
- The text you ask it to work on goes to the AI provider you chose, and nowhere else.
- Recent results stay on your machine for the dashboard's *Recent* list (the last 50).
- `~/.local/state/lekhak/lekhak.log` records events, such as which app and how many characters, never your text.

**How it avoids accidents.**
- Terminals never receive Ctrl+C (which would stop a running command); only selected text is read.
- If the original text can't be found when the result arrives, the result goes to the clipboard instead of
  overwriting something else, and the pill tells you.
- AI output is always shown as plain text.
- Codex runs read-only in an empty folder with its apps and browser switched off, but it can still read files.
  For text copied from untrusted web pages, prefer Claude Code or an API key.
- Don't use the hotkey in VS Code's built-in terminal: it can't be told apart from the editor, so Lekhak would
  press Ctrl+C there. Typing `?fix` works fine.

**Turning things off.**
- Pause everything: right-click the bar icon.
- Stop only the typing listener: dashboard → *Fix as I type*, or `systemctl --user disable --now lekhak-listen`.

---

## Install

**As an Omarchy plugin** (recommended):

```bash
omarchy plugin add https://github.com/sudeepbogati7/lekhak.git --enable
~/.config/omarchy/plugins/sodeep.lekhak/install.sh            # or add --no-auto for hotkey only
```

Update with `omarchy plugin update sodeep.lekhak`, then run `install.sh` again.

**From the AUR** (with `paru` or `yay`):

```bash
paru -S lekhak
lekhak-setup            # as your normal user; run it again after each upgrade
```

**From a clone:**

```bash
git clone https://github.com/sudeepbogati7/lekhak.git && cd lekhak
./install.sh
```

`install.sh` is safe to run again; it only changes what isn't set up yet. It copies the plugin into
`~/.config/omarchy/plugins/sodeep.lekhak`, puts the icon on the bar, adds the Super + Alt + W hotkey to
`~/.config/hypr/bindings.lua`, sets up keyboard access and the `lekhak-listen` service (unless `--no-auto`),
and lists the AI tools it found.

**Requirements:** Omarchy (Hyprland), Python 3.10+, `wl-clipboard`, `wtype`, `rsync`, and `libsecret` with
`gnome-keyring` to save API keys. Triggers are spotted assuming a US keyboard layout; if you type in another
layout through an input method, switch to English before typing `?fix`.

### Uninstall

```bash
systemctl --user disable --now lekhak-listen
rm ~/.config/systemd/user/lekhak-listen.service
omarchy plugin remove sodeep.lekhak          # or, for the AUR package: sudo pacman -R lekhak
```

Then delete the Lekhak line from `~/.config/hypr/bindings.lua`. Settings are in `~/.config/lekhak` and history
in `~/.local/state/lekhak`. To remove keyboard access: `sudo gpasswd -d $USER input`.

---

## Troubleshooting

| Problem | Try |
|---|---|
| Typing `?fix` does nothing | Run `systemctl --user status lekhak-listen`. If it reports no keyboard access, run `install.sh` again. Check that *Fix as I type* is on and Lekhak isn't paused. |
| The pill says no AI is set up | Bar icon → Providers: sign in to Claude Code or Codex, or add a key. **Send test** checks it. |
| The result was copied instead of replaced | The original text had changed or its window was closed. Paste with Ctrl+V (Ctrl+Shift+V in terminals). |
| Super + Alt + W does nothing | Check the Lekhak line is in `~/.config/hypr/bindings.lua`, then run `hyprctl reload`. |
| The bar icon is missing | `omarchy bar put sodeep.lekhak --section right`, then `omarchy-restart-shell`. |
| Anything else | `tail -20 ~/.local/state/lekhak/lekhak.log` shows what happened (never your text). Include it when you open an issue. |

---

## Command line

The command is `~/.config/omarchy/plugins/sodeep.lekhak/bin/lekhak` (add an alias `lekhak` if you like):

```bash
lekhak status                                   # provider, pause state, listener
lekhak detect                                   # which AI tools are installed and signed in
lekhak test [provider]                          # send a short test
echo "teh text" | lekhak run fix --no-paste     # run a template on stdin
lekhak stats --days 7                           # usage numbers
lekhak history                                  # recent results
lekhak keys add gemini work < keyfile           # add a key, read from stdin
lekhak config get                               # current settings as JSON
```

Shell IPC: `omarchy-shell sodeep.lekhak toggle|providers|templates`.

## Develop

```bash
python3 -m unittest discover -s tests -t .     # 100+ tests; no network or real keyboard needed
./install.sh                                   # copy your working tree into the plugin folder
```

The Python core (`lekhak/`) uses only the standard library. The UI is QML for the Omarchy shell
(`BarWidget.qml`, `Picker.qml`, `ui/`). The AUR package is in `packaging/aur/`.

## License

MIT. See [LICENSE](LICENSE).

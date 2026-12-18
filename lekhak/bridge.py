"""Reads text from, and writes text into, whatever window has focus (Wayland: wl-clipboard + wtype)."""
import re
import base64, json, os, subprocess, time
from pathlib import Path

TERMINALS = {"alacritty", "kitty", "foot", "footclient", "ghostty", "com.mitchellh.ghostty", "org.wezfurlong.wezterm",
             "wezterm", "xterm", "konsole", "org.gnome.console", "gnome-terminal-server", "tilix", "st", "urxvt",
             "org.gnome.ptyxis", "ptyxis", "xfce4-terminal", "terminator", "dev.warp.warp", "warp", "rio",
             "contour", "blackbox", "com.raggesilver.blackbox"}
CLIP_MAX = 20 * 1024 * 1024


def _sleep(seconds: float) -> None:
    scale = float(os.environ.get("LEKHAK_DELAY_SCALE", "1"))
    if scale > 0:
        time.sleep(seconds * scale)


def _run(argv, stdin=None, timeout=5, binary=False):
    try:
        kw = {"input": stdin} if stdin is not None else {"stdin": subprocess.DEVNULL}
        return subprocess.run(argv, text=not binary, capture_output=True, timeout=timeout, **kw)
    except (OSError, subprocess.TimeoutExpired):
        return None


# ---------- windows ----------

def active_window() -> dict:
    r = _run(["hyprctl", "activewindow", "-j"])
    try:
        d = json.loads(r.stdout) if r else {}
        return {"class": str(d.get("class", "")), "address": str(d.get("address", "")), "pid": int(d.get("pid") or 0),
                "tags": [str(t) for t in (d.get("tags") or [])]}
    except (ValueError, AttributeError, TypeError):
        return {"class": "", "address": "", "pid": 0, "tags": []}


def active_class() -> str:
    return active_window()["class"]


def _has_pty_child(pid: int) -> bool:
    """True when a direct child of the window's process reads from a pseudo-terminal (a terminal emulator)."""
    if pid <= 0:
        return False
    proc = Path(os.environ.get("LEKHAK_PROC", "/proc"))
    children = []
    try:
        for task in (proc / str(pid) / "task").iterdir():
            try:
                children += (task / "children").read_text().split()
            except OSError:
                pass
    except OSError:
        return False
    for child in children[:64]:
        try:
            if os.readlink(proc / child / "fd" / "0").startswith("/dev/pts/"):
                return True
        except OSError:
            continue
    return False


def is_terminal(win) -> bool:
    if isinstance(win, str):
        win = {"class": win, "pid": 0}
    cls = str(win.get("class", "")).lower()
    if cls in TERMINALS or cls.startswith("org.omarchy."):
        return True
    if any(t.rstrip("*") == "terminal" for t in win.get("tags", [])):  # Omarchy's own terminal tag
        return True
    return _has_pty_child(int(win.get("pid") or 0))


# ---------- clipboard ----------

def read_clipboard():
    """Snapshot of the clipboard as {"type", "b64"} (any MIME type, text preferred), or None when empty."""
    types = _run(["wl-paste", "--list-types"])
    if not types or types.returncode != 0:
        return None
    offered = [t for t in types.stdout.split() if t]
    if not offered:
        return None
    textish = [t for t in offered if t.startswith("text/plain") or t in ("UTF8_STRING", "STRING", "TEXT")]
    # Files and images first: restoring them as text would lose them.
    special = [t for t in offered if t.startswith("image/") or t in ("text/uri-list", "x-special/gnome-copied-files")]
    mime = special[0] if special else (textish[0] if textish else offered[0])
    r = _run(["wl-paste", "--no-newline", "-t", mime] if mime.startswith("text") else ["wl-paste", "-t", mime], binary=True)
    if not r or r.returncode != 0 or len(r.stdout) > CLIP_MAX:
        return None
    return {"type": "text/plain" if mime in textish else mime, "b64": base64.b64encode(r.stdout).decode()}


def read_primary() -> str:
    r = _run(["wl-paste", "--primary", "--no-newline", "--type", "text/plain"], binary=True)
    return r.stdout.decode("utf-8", "replace") if r and r.returncode == 0 else ""


def set_clipboard(value) -> None:
    """value: None (clear), a str (text), or a snapshot from read_clipboard()."""
    if value is None:
        _run(["wl-copy", "--clear"])
    elif isinstance(value, str):
        _run(["wl-copy", "--type", "text/plain"], stdin=value)
    elif isinstance(value, dict) and value.get("b64") is not None:
        data = base64.b64decode(value["b64"])
        mime = value.get("type") or "text/plain"
        if mime == "text/plain":
            _run(["wl-copy", "--type", "text/plain"], stdin=data.decode("utf-8", "replace"))
        else:
            _run(["wl-copy", "--type", mime], stdin=data, binary=True)


def clipboard_text() -> str | None:
    """The clipboard's plain text right now (for pastes the listener sees), or None."""
    r = _run(["wl-paste", "--no-newline", "--type", "text/plain"], binary=True, timeout=1)
    if not r or r.returncode != 0:
        return None
    return r.stdout[:200_000].decode("utf-8", "replace") or None


def clip_text(snapshot):
    if isinstance(snapshot, dict) and snapshot.get("type") == "text/plain":
        return base64.b64decode(snapshot["b64"]).decode("utf-8", "replace")
    return snapshot if isinstance(snapshot, str) else None


# ---------- keys ----------

def _key_state(mods: str, key: str, state: str) -> bool:
    spec = f'hl.dsp.send_key_state({{ mods = "{mods}", key = "{key}", state = "{state}" }})'
    r = _run(["hyprctl", "dispatch", spec])
    return bool(r) and r.returncode == 0 and "error" not in (r.stdout or "").lower()


def _shortcut(mods: str, key: str) -> None:
    """Press a chord through Hyprland itself. A virtual keyboard (wtype) won't do: the user's still-held
    Super/Alt from the hotkey merge into the injected chord at the seat. (Same as Omarchy's Super+C.)"""
    if _key_state(mods, key, "down"):
        _sleep(0.05)
        _key_state(mods, key, "up")
        return
    wmods = {"CTRL": "ctrl", "SHIFT": "shift", "ALT": "alt"}
    args = []
    for m in mods.split():
        args += ["-M", wmods[m]]
    args += ["-k", key] if len(key) > 1 else [key.lower()]
    for m in reversed(mods.split()):
        args += ["-m", wmods[m]]
    _run(["wtype", *args])


def _copy_now() -> str:
    """Press Ctrl+C and read the result, waiting up to ~0.6s for slow apps (Electron: VS Code, Discord…)."""
    _run(["wl-copy", "--clear"])
    _shortcut("CTRL", "C")
    scale = float(os.environ.get("LEKHAK_DELAY_SCALE", "1"))
    deadline = time.monotonic() + 0.6 * scale
    _sleep(0.1)
    while True:
        r = _run(["wl-paste", "--no-newline", "--type", "text/plain"], binary=True)
        text = r.stdout.decode("utf-8", "replace") if r and r.returncode == 0 else ""
        if text or time.monotonic() >= deadline:
            return text
        _sleep(0.05)


def focus_window(address: str) -> bool:
    """Bring a window back to the front (by Hyprland address) so a result lands where it was asked for."""
    if not re.fullmatch(r"0x[0-9a-fA-F]+", address or ""):
        return False
    r = _run(["hyprctl", "dispatch", f'hl.dsp.focus({{ window = "address:{address}" }})'])
    _sleep(0.15)
    return bool(r) and r.returncode == 0


def capture() -> dict:
    """{text, source: selection|field|terminal|'', clip, window, address, primaryMatch}."""
    win = active_window()
    base = {"window": win["class"], "address": win["address"]}
    if is_terminal(win):
        # Never press Ctrl+C/Ctrl+A in a terminal (SIGINT, tmux prefix, vim increments).
        return {**base, "text": read_primary().strip(), "source": "terminal", "clip": None, "primaryMatch": False}
    old = read_clipboard()
    primary = read_primary()
    _sleep(0.05)
    copied = _copy_now()
    if copied.strip() and copied.strip() == primary.strip():
        return {**base, "text": copied, "source": "selection", "clip": old, "primaryMatch": True}
    _shortcut("CTRL", "A")
    _sleep(0.05)
    copied = _copy_now()
    if copied.strip():
        match = read_primary().strip() == copied.strip()
        return {**base, "text": copied, "source": "field", "clip": old, "primaryMatch": match}
    set_clipboard(old)
    return {**base, "text": "", "source": "", "clip": old, "primaryMatch": False}


def paste(text: str, mode: str, restore=None) -> None:
    """Paste so the app's own Undo works, then put the user's clipboard back.
    'below' inserts after the text and leaves the result on the clipboard, so it's never lost
    if the text was read-only (a received message, a web page)."""
    if mode == "below":
        _shortcut("", "Right")
        set_clipboard("\n\n" + text)
    else:
        set_clipboard(text)
    _sleep(0.1)
    _shortcut("SHIFT", "Insert")
    _sleep(0.3)
    set_clipboard(text if mode == "below" else restore)

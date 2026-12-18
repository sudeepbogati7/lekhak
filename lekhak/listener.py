"""Watches physical keyboards (evdev) for typed '?triggers'. Needs read access to /dev/input (the `input` group).
Only a short rolling buffer is kept, in memory; nothing typed is ever written anywhere."""
import os, re, select, struct, threading, time
from . import keymap

EVENT_FMT = "llHHi"
EVENT_SIZE = struct.calcsize(EVENT_FMT)
EV_KEY = 1
BTN_MIN, BTN_MAX = 0x110, 0x14f  # mouse/touchpad buttons
K = keymap.KEY


def parse_devices(text: str):
    kbds, pointers = [], []
    for block in text.strip().split("\n\n"):
        handlers = re.search(r"^H: Handlers=(.*)$", block, re.M)
        if not handlers:
            continue
        hs = handlers.group(1).split()
        ev = next((h for h in hs if h.startswith("event")), None)
        if not ev:
            continue
        keys = re.search(r"^B: KEY=(.*)$", block, re.M)
        words = keys.group(1).split() if keys else []
        low = int(words[-1], 16) if words else 0
        has_letters = bool(low & (1 << K["A"])) and bool(low & (1 << K["Z"]))
        if "kbd" in hs and has_letters:
            kbds.append(f"/dev/input/{ev}")
        elif any(h.startswith("mouse") for h in hs):
            pointers.append(f"/dev/input/{ev}")
    return kbds, pointers


def discover():
    try:
        with open("/proc/bus/input/devices") as f:
            return parse_devices(f.read())
    except OSError:
        return [], []


class Listener:
    def __init__(self, triggers, on_trigger):
        self.buffer = keymap.KeyBuffer(triggers)
        self.on_trigger = on_trigger
        self.mods = set()
        self.caps = False
        self.generation = 0  # bumps on every user key or click; lets a running fix see the user moved on

    def since_trigger(self):
        """Call right after a trigger fires: returns a function giving the text typed since, or None once the
        user clicks, presses Enter/arrows or a shortcut (the cursor may have moved)."""
        mark = self.buffer.resets
        return lambda: self.buffer.text if self.buffer.resets == mark else None

    def handle(self, code, value, pointer=False):
        if pointer:
            if BTN_MIN <= code <= BTN_MAX and value == 1:
                self.buffer.reset()
                self.generation += 1
            return
        if code in (K["LEFTSHIFT"], K["RIGHTSHIFT"], K["LEFTCTRL"], K["RIGHTCTRL"], K["LEFTALT"], K["RIGHTALT"],
                    K["LEFTMETA"], K["RIGHTMETA"]):
            (self.mods.add if value else self.mods.discard)(code)
            return
        if code == K["CAPSLOCK"]:
            if value == 1:
                self.caps = not self.caps
            return
        if value:
            self.generation += 1
        m = self.mods
        hit = self.buffer.feed(code, value,
                               shift=bool(m & {K["LEFTSHIFT"], K["RIGHTSHIFT"]}),
                               ctrl=bool(m & {K["LEFTCTRL"], K["RIGHTCTRL"]}),
                               alt=bool(m & {K["LEFTALT"], K["RIGHTALT"]}),
                               meta=bool(m & {K["LEFTMETA"], K["RIGHTMETA"]}), caps=self.caps)
        if hit:
            text = self.buffer.text
            self.buffer.reset()
            self.on_trigger(hit, text)

    def loop(self, kbd_fds, pointer_fds, stop: threading.Event):
        fds = list(kbd_fds) + list(pointer_fds)
        pointers = set(pointer_fds)
        pending = {fd: b"" for fd in fds}
        while not stop.is_set() and fds:
            ready, _, _ = select.select(fds, [], [], 0.5)
            for fd in ready:
                try:
                    chunk = os.read(fd, EVENT_SIZE * 64)
                except BlockingIOError:
                    continue
                except OSError:
                    chunk = b""
                if not chunk:
                    fds.remove(fd)
                    continue
                data = pending[fd] + chunk
                usable = len(data) - len(data) % EVENT_SIZE
                pending[fd] = data[usable:]
                for off in range(0, usable, EVENT_SIZE):
                    _, _, etype, code, value = struct.unpack_from(EVENT_FMT, data, off)
                    if etype == EV_KEY:
                        self.handle(code, value, pointer=fd in pointers)
        return fds


def open_devices(paths):
    fds, errors = [], []
    for p in paths:
        try:
            fds.append(os.open(p, os.O_RDONLY | os.O_NONBLOCK))
        except OSError as e:
            errors.append(f"{p}: {e.strerror}")
    return fds, errors

"""US-layout key codes and the rolling buffer of recently typed characters (memory only, never stored)."""

MAX_BUFFER = 4000  # a pasted paragraph plus a ?(custom instruction); memory only

KEY = {"ESC": 1, "BACKSPACE": 14, "TAB": 15, "ENTER": 28, "LEFTCTRL": 29, "LEFTSHIFT": 42, "RIGHTSHIFT": 54,
       "LEFTALT": 56, "SPACE": 57, "CAPSLOCK": 58, "KPENTER": 96, "RIGHTCTRL": 97, "RIGHTALT": 100, "HOME": 102,
       "UP": 103, "PAGEUP": 104, "LEFT": 105, "RIGHT": 106, "END": 107, "DOWN": 108, "PAGEDOWN": 109,
       "INSERT": 110, "DELETE": 111, "LEFTMETA": 125, "RIGHTMETA": 126}

_ROWS = {2: "1!", 3: "2@", 4: "3#", 5: "4$", 6: "5%", 7: "6^", 8: "7&", 9: "8*", 10: "9(", 11: "0)", 12: "-_", 13: "=+",
         26: "[{", 27: "]}", 39: ";:", 40: "'\"", 41: "`~", 43: "\\|", 51: ",<", 52: ".>", 53: "/?", 57: "  "}
for _code, _ch in zip(range(16, 26), "qwertyuiop"):
    _ROWS[_code] = _ch + _ch.upper()
for _code, _ch in zip(range(30, 39), "asdfghjkl"):
    _ROWS[_code] = _ch + _ch.upper()
for _code, _ch in zip(range(44, 51), "zxcvbnm"):
    _ROWS[_code] = _ch + _ch.upper()
for _code, _pair in _ROWS.items():
    if _pair[0].isalpha():
        KEY[_pair[0].upper()] = _code

CHAR_TO_KEY = {}
for _code, _pair in _ROWS.items():
    CHAR_TO_KEY.setdefault(_pair[0], (_code, False))
    CHAR_TO_KEY.setdefault(_pair[1], (_code, True))

RESET_KEYS = {KEY[k] for k in ("ENTER", "KPENTER", "TAB", "ESC", "HOME", "END", "UP", "DOWN", "LEFT", "RIGHT",
                               "PAGEUP", "PAGEDOWN", "INSERT", "DELETE")}


class KeyBuffer:
    """A model of the text just typed and where the cursor is in it, kept in memory only.

    feed() returns a trigger name when the text ends with '?<trigger>', or the whole spec ('(make it rhyme)',
    'formal(add a greeting)') when it ends with '?(…)' / '?trigger(…)'. Editing with Backspace, the arrow keys,
    Ctrl+Backspace or End keeps the model; anything whose effect can't be known (a click, Home, Up/Down, a paste,
    a selection) clears it."""

    def __init__(self, triggers, paste_source=None):
        self.triggers = triggers  # callable -> list of enabled trigger words
        self.paste_source = paste_source  # callable -> current clipboard text (or None), read when you paste
        self.in_manager = False  # Omarchy's clipboard manager (Super+Ctrl+V) is open: keys go to it, not the box
        self.deferred_paste = False  # an entry was picked there; its text lands in the box
        self.text = ""
        self.cursor = 0
        self.resets = 0  # counts clears, so a caller can tell "typed on" from "clicked/moved away"

    def reset(self):
        self.text = ""
        self.cursor = 0
        self.resets += 1

    def click(self):
        """A mouse click: in the clipboard manager it picks an entry; anywhere else the cursor may have moved."""
        if self.in_manager:
            self.in_manager, self.deferred_paste = False, True
        else:
            self.reset()

    def _paste(self):
        pasted = self.paste_source() if self.paste_source else None
        if not pasted:
            self.reset()
            return None
        self._insert(pasted)
        if not self._at_end():
            return None
        return self._spec(self.text.rstrip()) or self._word()

    # ---- detection (only with the cursor at the end of the text) ----

    def _spec(self, text):
        from .config import SPEC_AT_END
        m = SPEC_AT_END.search(text)
        if m and (not m.group(1) or m.group(1).lower() in self.triggers()):
            return text[m.start() + 1:]  # '(instruction)' or 'template(extra)'
        return None

    def _word(self):
        idx = self.text.rfind("?")
        if idx >= 0:
            word = self.text[idx + 1:]
            if word and word.lower() in self.triggers():
                return word  # as typed ('?Fix' after a fast Shift); resolve() matches it case-insensitively
        return None

    def _at_end(self):
        return self.cursor == len(self.text)

    # ---- editing helpers ----

    def _word_start(self, pos):
        while pos > 0 and self.text[pos - 1] == " ":
            pos -= 1
        while pos > 0 and self.text[pos - 1] != " ":
            pos -= 1
        return pos

    def _word_end(self, pos):
        n = len(self.text)
        while pos < n and self.text[pos] == " ":
            pos += 1
        while pos < n and self.text[pos] != " ":
            pos += 1
        return pos

    def _insert(self, ch):
        self.text = self.text[:self.cursor] + ch + self.text[self.cursor:]
        self.cursor += len(ch)
        over = len(self.text) - MAX_BUFFER
        if over > 0:
            self.text = self.text[over:]
            self.cursor = max(0, self.cursor - over)

    def feed(self, code, value, shift=False, ctrl=False, alt=False, meta=False, caps=False):
        if value == 0:
            return None
        if self.in_manager:
            if code == KEY["ESC"]:
                self.in_manager = False
            elif code in (KEY["ENTER"], KEY["KPENTER"]):
                self.in_manager, self.deferred_paste = False, True
            return None
        if self.deferred_paste:
            self.deferred_paste = False
            self._paste()  # the clipboard now holds the entry the manager pasted
        if meta and ctrl and code == KEY["V"] and not alt:
            self.in_manager = True
            return None
        if not alt and ((ctrl and not meta and code == KEY["V"]) or (meta and not ctrl and code == KEY["V"])
                        or (shift and not ctrl and not meta and code == KEY["INSERT"])):
            # Ctrl+V, Ctrl+Shift+V (terminals), Super+V (Omarchy's universal paste) or Shift+Insert:
            # the pasted text is whatever is on the clipboard now.
            return self._paste()
        if meta and not ctrl and not alt and code == KEY["C"]:
            return None  # Omarchy's universal copy changes nothing
        if alt or meta:
            self.reset()
            return None
        if ctrl:
            if code == KEY["C"] or code == KEY["INSERT"]:
                return None  # copy changes nothing
            if code == KEY["BACKSPACE"] and not shift:
                start = self._word_start(self.cursor)
                self.text = self.text[:start] + self.text[self.cursor:]
                self.cursor = start
                return self._after_delete()
            if code in (KEY["LEFT"], KEY["RIGHT"]) and not shift:
                if code == KEY["LEFT"]:
                    if self.cursor == 0:
                        self.reset()
                    else:
                        self.cursor = self._word_start(self.cursor)
                    return None
                if self._at_end():
                    self.reset()
                    return None
                self.cursor = self._word_end(self.cursor)
                return self._spec(self.text.rstrip()) if self._at_end() else None
            self.reset()  # paste, undo, select-all…: the text is no longer known
            return None
        if code == KEY["BACKSPACE"]:
            if self.cursor == 0:
                self.text = self.text  # deleting text from before the buffer: the buffer itself is unchanged
                return None
            self.text = self.text[:self.cursor - 1] + self.text[self.cursor:]
            self.cursor -= 1
            return self._after_delete()
        if code == KEY["DELETE"]:
            if not self._at_end():
                self.text = self.text[:self.cursor] + self.text[self.cursor + 1:]
            return None
        if code in (KEY["LEFT"], KEY["RIGHT"], KEY["END"]):
            if shift:
                self.reset()  # selecting: the next key may replace an unknown span
                return None
            if code == KEY["LEFT"]:
                if self.cursor == 0:
                    self.reset()
                else:
                    self.cursor -= 1
                return None
            if code == KEY["RIGHT"]:
                if self._at_end():
                    self.reset()  # moved into text we never saw
                    return None
                self.cursor += 1
            else:
                self.cursor = len(self.text)
            return self._spec(self.text.rstrip()) if self._at_end() else None
        if code in RESET_KEYS:
            self.reset()
            return None
        pair = _ROWS.get(code)
        if not pair:
            return None
        ch = pair[1] if shift else pair[0]
        if caps and ch.isalpha():
            ch = ch.swapcase()
        self._insert(ch)
        if not self._at_end():
            return None
        if ch == ")":
            return self._spec(self.text)
        if ch == " ":
            return self._spec(self.text.rstrip())  # '?(…) ' — a space after the bracket also finishes it
        return self._word()

    def _after_delete(self):
        if not self._at_end():
            return None
        return self._spec(self.text) or self._word()

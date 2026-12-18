"""US-layout key codes and the rolling buffer of recently typed characters (memory only, never stored)."""

MAX_BUFFER = 500  # room for a sentence plus a ?(custom instruction)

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
    """Feed key events; returns a trigger name when the text typed so far ends with '?<trigger>', or the
    whole spec ('(make it rhyme)', 'formal(add a greeting)') when it ends with '?(…)' / '?trigger(…)'."""

    def __init__(self, triggers):
        self.triggers = triggers  # callable -> list of enabled trigger words
        self.text = ""
        self.resets = 0  # counts clears, so a caller can tell "typed on" from "clicked/moved away"

    def reset(self):
        self.text = ""
        self.resets += 1

    def feed(self, code, value, shift=False, ctrl=False, alt=False, meta=False, caps=False):
        if value == 0:
            return None
        if ctrl or alt or meta:
            self.reset()
            return None
        if code == KEY["BACKSPACE"]:
            self.text = self.text[:-1]
            return None
        if code in RESET_KEYS:
            self.reset()
            return None
        pair = _ROWS.get(code)
        if not pair:
            return None
        ch = pair[1] if shift else pair[0]
        if caps and ch.isalpha():
            ch = ch.swapcase()
        self.text = (self.text + ch)[-MAX_BUFFER:]
        if ch == ")":
            from .config import SPEC_AT_END
            m = SPEC_AT_END.search(self.text)
            if m and (not m.group(1) or m.group(1) in self.triggers()):
                return self.text[m.start() + 1:]  # '(instruction)' or 'template(extra)'
        idx = self.text.rfind("?")
        if idx >= 0:
            word = self.text[idx + 1:]
            if word and word in self.triggers():
                return word
        return None

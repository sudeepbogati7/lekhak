"""Pasted text counts like typed text."""
from tests.helpers import TempEnv
from lekhak import keymap, listener

K = keymap.KEY


class PasteTests(TempEnv):
    def setUp(self):
        super().setUp()
        self.clip = ["i has went to market"]
        self.buf = keymap.KeyBuffer(lambda: ["fix", "formal"], paste_source=lambda: self.clip[0])

    def type(self, s):
        hit = None
        for ch in s:
            code, shift = keymap.CHAR_TO_KEY[ch]
            hit = self.buf.feed(code, 1, shift=shift) or hit
        return hit

    def test_ctrl_v_then_typed_trigger_includes_pasted_text(self):
        self.buf.feed(K["V"], 1, ctrl=True)
        self.assertEqual(self.type(" ?fix"), "fix")
        self.assertEqual(self.buf.text, "i has went to market ?fix")

    def test_terminal_paste_shortcuts(self):
        self.buf.feed(K["V"], 1, ctrl=True, shift=True)
        self.assertEqual(self.buf.text, "i has went to market")
        self.buf.reset()
        self.buf.feed(K["INSERT"], 1, shift=True)
        self.assertEqual(self.buf.text, "i has went to market")

    def test_paste_inserts_at_cursor(self):
        self.type("ab")
        self.buf.feed(K["LEFT"], 1)
        self.clip[0] = "XY"
        self.buf.feed(K["V"], 1, ctrl=True)
        self.assertEqual(self.buf.text, "aXYb")

    def test_pasted_text_ending_with_trigger_fires(self):
        self.clip[0] = "can u send it ?formal"
        self.assertEqual(self.buf.feed(K["V"], 1, ctrl=True), "formal")

    def test_unreadable_clipboard_clears(self):
        self.type("abc")
        self.clip[0] = None
        self.buf.feed(K["V"], 1, ctrl=True)
        self.assertEqual(self.buf.text, "")

    def test_long_paste_keeps_the_end(self):
        self.clip[0] = "word " * 2000
        self.buf.feed(K["V"], 1, ctrl=True)
        self.assertLessEqual(len(self.buf.text), keymap.MAX_BUFFER)
        self.assertTrue(self.buf.text.endswith("word "))

    def test_listener_passes_paste_source_and_fires_with_pasted_text(self):
        fired = []
        lst = listener.Listener(lambda: ["fix"], lambda s, x: fired.append((s, x)), delay=0,
                                paste_source=lambda: "teh cat")
        lst.handle(K["LEFTCTRL"], 1); lst.handle(K["V"], 1); lst.handle(K["V"], 0); lst.handle(K["LEFTCTRL"], 0)
        for ch in " ?fix":
            code, shift = keymap.CHAR_TO_KEY[ch]
            if shift: lst.handle(K["LEFTSHIFT"], 1)
            lst.handle(code, 1); lst.handle(code, 0)
            if shift: lst.handle(K["LEFTSHIFT"], 0)
        lst.tick()
        self.assertEqual(fired, [("fix", "teh cat ?fix")])


class OmarchyPasteTests(TempEnv):
    """Omarchy pastes with Super+V and has a clipboard manager on Super+Ctrl+V."""
    def setUp(self):
        super().setUp()
        self.clip = ["i has went to market"]
        self.buf = keymap.KeyBuffer(lambda: ["fix"], paste_source=lambda: self.clip[0])

    def type(self, s):
        hit = None
        for ch in s:
            code, shift = keymap.CHAR_TO_KEY[ch]
            hit = self.buf.feed(code, 1, shift=shift) or hit
        return hit

    def test_super_v_is_a_paste(self):
        self.buf.feed(K["V"], 1, meta=True)
        self.assertEqual(self.type(" ?fix"), "fix")
        self.assertEqual(self.buf.text, "i has went to market ?fix")

    def test_super_c_keeps_text(self):
        self.type("abc")
        self.buf.feed(K["C"], 1, meta=True)
        self.assertEqual(self.buf.text, "abc")

    def test_clipboard_manager_pick_then_type(self):
        self.type("x")
        self.buf.feed(K["V"], 1, meta=True, ctrl=True)   # opens Omarchy's clipboard manager
        self.type("mark")                                 # filtering inside the panel, not the text box
        self.buf.feed(K["DOWN"], 1)
        self.clip[0] = "chosen entry"                     # the manager puts the pick on the clipboard
        self.buf.feed(K["ENTER"], 1)                      # …and pastes it into the box
        self.assertEqual(self.type(" ?fix"), "fix")
        self.assertEqual(self.buf.text, "xchosen entry ?fix")

    def test_clipboard_manager_cancelled(self):
        self.type("ab")
        self.buf.feed(K["V"], 1, meta=True, ctrl=True)
        self.type("zz")
        self.buf.feed(K["ESC"], 1)
        self.type("c")
        self.assertEqual(self.buf.text, "abc")

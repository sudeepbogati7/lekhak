import os
from tests.helpers import TempEnv
from tests.fakes import install_wayland_fakes, write
from lekhak import bridge


class BridgeTests(TempEnv):
    def setUp(self):
        super().setUp()
        os.environ["LEKHAK_DELAY_SCALE"] = "0"

    def test_capture_prefers_selection(self):
        install_wayland_fakes(self)
        write(self, "clip.txt", "OLD")
        write(self, "selection.txt", "hey u")
        write(self, "primary.txt", "hey u")
        cap = bridge.capture()
        self.assertEqual((cap["text"], cap["source"], bridge.clip_text(cap["clip"])), ("hey u", "selection", "OLD"))
        self.assertNotIn("KEY CTRL A", self.calls())

    def test_capture_ignores_line_copy(self):
        # Editor copied the whole line (no real selection, primary differs) -> select the field instead.
        install_wayland_fakes(self)
        write(self, "selection.txt", "a whole line\n")
        write(self, "primary.txt", "something stale")
        write(self, "field.txt", "the full field")
        cap = bridge.capture()
        self.assertEqual((cap["text"], cap["source"]), ("the full field", "field"))

    def test_capture_falls_back_to_field(self):
        install_wayland_fakes(self)
        write(self, "field.txt", "i has apple")
        cap = bridge.capture()
        self.assertEqual((cap["text"], cap["source"]), ("i has apple", "field"))
        self.assertIn("KEY CTRL A", self.calls())

    def test_capture_empty_restores_clipboard(self):
        install_wayland_fakes(self)
        write(self, "clip.txt", "OLD")
        cap = bridge.capture()
        self.assertEqual(cap["text"], "")
        self.assertEqual((self.root / "clip.txt").read_text(), "OLD")

    def test_terminal_uses_primary_without_keys(self):
        install_wayland_fakes(self, window_class="Alacritty")
        write(self, "primary.txt", "ls -la teh dir")
        cap = bridge.capture()
        self.assertEqual((cap["text"], cap["source"]), ("ls -la teh dir", "terminal"))
        self.assertFalse(any(c.startswith("KEY") for c in self.calls()))

    def test_paste_order(self):
        install_wayland_fakes(self)
        bridge.paste("Hello.", "replace", restore="OLD")
        calls = [c for c in self.calls() if c.startswith(("COPY", "KEY"))]
        self.assertEqual(calls, ["COPY Hello.", "KEY SHIFT Insert", "COPY OLD"])

    def test_paste_below_moves_to_end_first(self):
        install_wayland_fakes(self)
        bridge.paste("Reply.", "below", restore=None)
        wt = [c for c in self.calls() if c.startswith("KEY")]
        self.assertEqual(wt[0], "KEY  Right")
        self.assertNotIn("KEY  Return", wt)

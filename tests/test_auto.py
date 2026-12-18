"""Typed-trigger flow: '?fix' typed anywhere fixes the text before it."""
import os
from unittest import mock
from tests.helpers import TempEnv
from tests.fakes import install_wayland_fakes, write
from lekhak import auto, config

OK = {"ok": True, "text": "Hey, you.", "provider": "claude", "model": "haiku", "ms": 5, "notice": None, "mode": "replace"}


class AutoTests(TempEnv):
    def setUp(self):
        super().setUp()
        os.environ["LEKHAK_DELAY_SCALE"] = "0"
        self.gen = [0]

    def run_auto(self, typed, router_result=OK, side_effect=None):
        with mock.patch("lekhak.router.run", return_value=router_result, side_effect=side_effect) as r:
            out = auto.handle("fix", typed, lambda: self.gen[0])
        return out, r

    def keys(self):
        return [c for c in self.calls() if c.startswith(("KEY", "WTYPE"))]

    def test_gui_fixes_text_before_cursor(self):
        install_wayland_fakes(self)
        write(self, "clip.txt", "OLD")
        write(self, "before.txt", "hey u ?fix")
        out, r = self.run_auto("u ?fix")
        self.assertEqual(r.call_args.args[2], "hey u")
        self.assertIn("COPY Hey, you.", self.calls())
        self.assertIn("KEY SHIFT Insert", self.calls())
        self.assertEqual((self.root / "clip.txt").read_text(), "OLD")
        # text was deselected while the AI worked, then reselected before pasting
        ks = self.keys()
        self.assertLess(ks.index("KEY  Right"), ks.index("KEY SHIFT Insert"))
        self.assertEqual(ks.count("KEY CTRL SHIFT Home"), 2)

    def test_gui_huge_field_uses_current_line(self):
        install_wayland_fakes(self)
        write(self, "before.txt", ("para\n" * 100) + "last line teh ?fix")
        write(self, "line.txt", "last line teh ?fix")
        out, r = self.run_auto("teh ?fix")
        self.assertEqual(r.call_args.args[2], "last line teh")
        self.assertIn("KEY SHIFT Home", self.calls())

    def test_gui_falls_back_to_typed_text(self):
        install_wayland_fakes(self)  # app ignores Ctrl+Shift+Home: nothing to copy
        out, r = self.run_auto("hey u ?fix")
        self.assertEqual(r.call_args.args[2], "hey u")
        bs = [c for c in self.calls() if c.startswith("WTYPE")][0]
        self.assertEqual(bs.count("BackSpace"), len("hey u ?fix"))
        self.assertIn("KEY SHIFT Insert", self.calls())

    def test_terminal_erases_typed_and_pastes_with_ctrl_shift_v(self):
        install_wayland_fakes(self, window_class="Alacritty")
        out, r = self.run_auto("git comit teh fix ?fix")
        self.assertEqual(r.call_args.args[2], "git comit teh fix")
        self.assertNotIn("KEY CTRL C", self.calls())
        self.assertNotIn("KEY CTRL SHIFT Home", self.calls())
        bs = [c for c in self.calls() if c.startswith("WTYPE")][0]
        self.assertEqual(bs.count("BackSpace"), len("git comit teh fix ?fix"))
        self.assertIn("KEY CTRL SHIFT V", self.calls())

    def pasted(self):
        """Text on the clipboard at the moment of the paste keystroke."""
        calls = self.calls()
        i = calls.index("KEY SHIFT Insert") if "KEY SHIFT Insert" in calls else calls.index("KEY CTRL SHIFT V")
        return [c[5:] for c in calls[:i] if c.startswith("COPY ")][-1]

    def test_kept_typing_replaces_and_keeps_new_words(self):
        install_wayland_fakes(self)
        write(self, "before.txt", "hey u ?fix")
        def typing(*a, **k):
            write(self, "before.txt", "hey u ?fix and more")  # user typed on while the AI worked
            return OK
        out, r = self.run_auto("u ?fix", side_effect=typing)
        self.assertEqual(self.pasted(), "Hey, you. and more")

    def test_earlier_text_edited_still_replaces_the_fixed_part(self):
        install_wayland_fakes(self)
        write(self, "before.txt", "hey u ?fix")
        def edited(*a, **k):
            write(self, "before.txt", "Intro. hey u ?fix")
            return OK
        self.run_auto("u ?fix", side_effect=edited)
        self.assertEqual(self.pasted(), "Intro. Hey, you.")

    def test_window_changed_refocuses_and_replaces(self):
        install_wayland_fakes(self)
        write(self, "addr.txt", "0xabc")
        write(self, "before.txt", "hey u ?fix")
        def switched(*a, **k):
            write(self, "addr.txt", "0x999")
            return OK
        self.run_auto("u ?fix", side_effect=switched)
        calls = self.calls()
        self.assertIn("FOCUS 0xabc", calls)
        self.assertLess(calls.index("FOCUS 0xabc"), calls.index("KEY SHIFT Insert"))
        self.assertEqual(self.pasted(), "Hey, you.")

    def test_slow_app_clipboard_still_replaces(self):
        install_wayland_fakes(self)
        os.environ["LEKHAK_DELAY_SCALE"] = "1"
        write(self, "before.txt", "hey u ?fix")
        write(self, "slowcopy", "")
        self.run_auto("u ?fix")
        self.assertEqual(self.pasted(), "Hey, you.")
        self.assertFalse(any(c.startswith("WTYPE") for c in self.calls()))  # replaced via selection, not retyped

    def test_terminal_kept_typing_keeps_new_words(self):
        install_wayland_fakes(self, window_class="Alacritty")
        with mock.patch("lekhak.router.run", return_value=OK):
            gens = iter([0] + [1] * 10)  # the user typed " more" while the AI worked
            auto.handle("fix", "teh ?fix", lambda: next(gens), since=lambda: " more")
        bs = [c for c in self.calls() if c.startswith("WTYPE")][0]
        self.assertEqual(bs.count("BackSpace"), len("teh ?fix") + len(" more"))
        self.assertEqual(self.pasted(), "Hey, you. more")

    def test_paused_or_auto_off_does_nothing(self):
        install_wayland_fakes(self)
        cfg = config.load(); cfg["autoTrigger"] = False; config.save(cfg)
        out, r = self.run_auto("u ?fix")
        r.assert_not_called()
        self.assertEqual(self.keys(), [])

    def test_ai_failure_leaves_text_and_notifies(self):
        install_wayland_fakes(self)
        write(self, "before.txt", "hey u ?fix")
        out, r = self.run_auto("u ?fix", router_result={"ok": False, "error": "Groq's limit is reached."})
        self.assertNotIn("KEY SHIFT Insert", self.calls())
        self.assertTrue(any(c.startswith("NOTIFY") and "limit" in c for c in self.calls()))

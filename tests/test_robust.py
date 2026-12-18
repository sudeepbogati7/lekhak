"""Real-world robustness: touchpads, capitals, slow apps, and what gets logged."""
import os
from unittest import mock
from tests.helpers import TempEnv
from tests.fakes import install_wayland_fakes, write
from lekhak import auto, keymap, listener, paths

K = keymap.KEY
OK = {"ok": True, "text": "Done.", "provider": "claude", "model": "haiku", "ms": 5, "notice": None, "mode": "replace"}
BTN_LEFT, BTN_TOOL_FINGER, BTN_TOUCH = 0x110, 0x145, 0x14a


def typer(lst):
    def type_(s):
        for ch in s:
            code, shift = keymap.CHAR_TO_KEY[ch]
            if shift: lst.handle(K["LEFTSHIFT"], 1)
            lst.handle(code, 1); lst.handle(code, 0)
            if shift: lst.handle(K["LEFTSHIFT"], 0)
    return type_


class PointerTests(TempEnv):
    def test_resting_palm_on_touchpad_does_not_clear(self):
        fired = []
        lst = listener.Listener(lambda: ["fix"], lambda s, x: fired.append((s, x)), delay=0)
        t = typer(lst)
        t("hello ?f")
        lst.handle(BTN_TOOL_FINGER, 1, pointer=True)
        lst.handle(BTN_TOUCH, 1, pointer=True)
        t("ix")
        lst.tick()
        self.assertEqual(fired, [("fix", "hello ?fix")])

    def test_real_click_still_clears(self):
        lst = listener.Listener(lambda: ["fix"], lambda s, x: None)
        typer(lst)("hello")
        lst.handle(BTN_LEFT, 1, pointer=True)
        self.assertEqual(lst.buffer.text, "")


class CapitalsTests(TempEnv):
    def test_capitalised_trigger_counts(self):
        buf = keymap.KeyBuffer(lambda: ["fix", "formal"])
        hit = None
        for ch in "hey ?Fix":
            code, shift = keymap.CHAR_TO_KEY[ch]
            hit = buf.feed(code, 1, shift=shift) or hit
        self.assertEqual(hit, "Fix")
        from lekhak import config
        self.assertEqual(config.resolve(config.load(), "Fix")["trigger"], "fix")
        self.assertEqual(config.resolve(config.load(), "FORMAL(be brief)")["trigger"], "formal")


class AutoRobustTests(TempEnv):
    def setUp(self):
        super().setUp()
        os.environ["LEKHAK_DELAY_SCALE"] = "0"

    def test_slow_app_copy_is_retried(self):
        install_wayland_fakes(self)
        from lekhak import bridge
        copies = iter(["roses are red ?(make it rhym", "roses are red ?(make it rhyme)", "roses are red ?(make it rhyme)"])
        with mock.patch.object(bridge, "_copy_now", side_effect=lambda: next(copies)), \
             mock.patch("lekhak.router.run", return_value=OK) as r:
            auto.handle("(make it rhyme)", "?(make it rhyme)", lambda: 0)
        self.assertEqual(r.call_args.args[2], "roses are red")

    def test_nothing_before_trigger_tells_the_user(self):
        install_wayland_fakes(self)
        self.fake("notify-send", 'echo "NOTIFY $*" >> "$LOG"\n')
        with mock.patch("lekhak.router.run", return_value=OK) as r:
            auto.handle("(reply with ok)", "?(reply with ok)", lambda: 0)
        r.assert_not_called()
        self.assertTrue(any(c.startswith("NOTIFY") and "text before" in c for c in self.calls()))

    def test_log_never_contains_custom_instruction(self):
        install_wayland_fakes(self)
        write(self, "before.txt", "secret plans ?(reply with my bank pin)")
        with mock.patch("lekhak.router.run", return_value=OK):
            auto.handle("(reply with my bank pin)", "x ?(reply with my bank pin)", lambda: 0)
        log = (paths.state_dir() / "lekhak.log").read_text()
        self.assertNotIn("bank pin", log)
        self.assertIn("trigger=custom", log)

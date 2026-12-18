"""Custom instructions: ?(anything) and ?template(extra)."""
import os
from unittest import mock
from tests.helpers import TempEnv
from tests.fakes import install_wayland_fakes, write
from lekhak import auto, config, keymap, listener

K = keymap.KEY
OK = {"ok": True, "text": "Done text.", "provider": "claude", "model": "haiku", "ms": 5, "notice": None, "mode": "replace"}


class ResolveTests(TempEnv):
    def setUp(self):
        super().setUp()
        self.cfg = config.load()

    def test_free_instruction(self):
        t = config.resolve(self.cfg, "(make it rhyme)")
        self.assertEqual((t["trigger"], t["mode"], t["prompt"]), ("custom", "replace", "make it rhyme"))

    def test_reply_like_instruction_goes_below(self):
        for instr in ("reply saying I'm busy", "Respond politely", "answer briefly"):
            self.assertEqual(config.resolve(self.cfg, f"({instr})")["mode"], "below", instr)

    def test_template_with_extra(self):
        t = config.resolve(self.cfg, "formal(mention the deadline is Friday)")
        self.assertEqual(t["trigger"], "formal")
        self.assertEqual(t["mode"], "replace")
        self.assertIn("polite, professional", t["prompt"])
        self.assertIn("mention the deadline is Friday", t["prompt"])
        self.assertEqual(config.resolve(self.cfg, "reply(say I'm busy)")["mode"], "below")

    def test_unknown_or_disabled_or_empty(self):
        self.assertIsNone(config.resolve(self.cfg, "nope(x)"))
        self.assertIsNone(config.resolve(self.cfg, "()"))
        self.assertIsNone(config.resolve(self.cfg, "(   )"))
        self.cfg["templates"][0]["enabled"] = False  # fix
        self.assertIsNone(config.resolve(self.cfg, "fix(x)"))
        self.assertEqual(config.resolve(self.cfg, "formal")["trigger"], "formal")

    def test_split_trigger_handles_instructions(self):
        text, t = config.split_trigger(self.cfg, "hey u ?(make it rhyme)")
        self.assertEqual(text, "hey u")
        self.assertEqual(t["prompt"], "make it rhyme")
        text, t = config.split_trigger(self.cfg, "is this ok? ?formal(keep it short)")
        self.assertEqual(text, "is this ok?")
        self.assertEqual(t["trigger"], "formal")


class TypedDetectionTests(TempEnv):
    def setUp(self):
        super().setUp()
        self.fired = []
        self.now = [100.0]
        self.lst = listener.Listener(lambda: ["fix", "formal", "reply"], lambda s, x: self.fired.append((s, x)),
                                     delay=0.5, clock=lambda: self.now[0])

    def type(self, s):
        for ch in s:
            code, shift = keymap.CHAR_TO_KEY[ch]
            if shift: self.lst.handle(K["LEFTSHIFT"], 1)
            self.lst.handle(code, 1); self.lst.handle(code, 0)
            if shift: self.lst.handle(K["LEFTSHIFT"], 0)

    def test_word_trigger_waits_then_fires(self):
        self.type("teh ?fix")
        self.lst.tick()
        self.assertEqual(self.fired, [])
        self.now[0] += 0.6
        self.lst.tick()
        self.assertEqual(self.fired, [("fix", "teh ?fix")])

    def test_bracket_after_word_waits_for_instruction(self):
        self.type("got your msg ?reply")
        self.type("(say I'm busy)")
        self.assertEqual(self.fired, [("reply(say I'm busy)", "got your msg ?reply(say I'm busy)")])
        self.now[0] += 1
        self.lst.tick()
        self.assertEqual(len(self.fired), 1)  # the plain ?reply never fires

    def test_free_instruction_fires_on_close(self):
        self.type("roses are red ?(make it rhyme better)")
        self.assertEqual(self.fired, [("(make it rhyme better)", "roses are red ?(make it rhyme better)")])

    def test_question_mark_inside_instruction(self):
        self.type("hi ?(is this polite?)")
        self.assertEqual(self.fired[0][0], "(is this polite?)")

    def test_longer_word_cancels(self):
        self.type("?fixing")
        self.now[0] += 1
        self.lst.tick()
        self.assertEqual(self.fired, [])

    def test_unknown_template_with_bracket_ignored(self):
        self.type("x ?nope(y)")
        self.assertEqual(self.fired, [])


class CustomFlowTests(TempEnv):
    def setUp(self):
        super().setUp()
        os.environ["LEKHAK_DELAY_SCALE"] = "0"

    def test_auto_runs_free_instruction(self):
        install_wayland_fakes(self)
        write(self, "before.txt", "roses are red ?(make it rhyme)")
        with mock.patch("lekhak.router.run", return_value=OK) as r:
            auto.handle("(make it rhyme)", "red ?(make it rhyme)", lambda: 0)
        self.assertEqual(r.call_args.args[1]["prompt"], "make it rhyme")
        self.assertEqual(r.call_args.args[2], "roses are red")
        self.assertIn("KEY SHIFT Insert", self.calls())

    def test_hotkey_runs_instruction_suffix(self):
        from tests.test_cli import run_cli
        install_wayland_fakes(self)
        self.fake("omarchy-shell", 'echo "SHELL $*" >> "$LOG"\n')
        write(self, "field.txt", "hey u ?formal(sign it Sudeep)")
        with mock.patch("lekhak.router.run", return_value=OK) as r:
            run_cli("trigger")
        self.assertIn("sign it Sudeep", r.call_args.args[1]["prompt"])
        self.assertEqual(r.call_args.args[2], "hey u")

    def test_apply_accepts_instruction_from_picker(self):
        from tests.test_cli import run_cli
        from lekhak import paths
        install_wayland_fakes(self)
        self.fake("omarchy-shell", 'echo "SHELL $*" >> "$LOG"\n')
        write(self, "field.txt", "hey u")
        run_cli("trigger")
        cid = next((paths.state_dir() / "captures").glob("*.json")).stem
        with mock.patch("lekhak.router.run", return_value=OK) as r:
            run_cli("apply", cid, "(make it a haiku)")
        self.assertEqual(r.call_args.args[1]["prompt"], "make it a haiku")

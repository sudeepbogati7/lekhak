import os, struct, threading, time
from tests.helpers import TempEnv
from lekhak import keymap, listener

EV_KEY = 1
K = keymap.KEY  # name -> code


def press(buf, name, shift=False):
    return buf.feed(K[name], 1, shift=shift)


class KeyBufferTests(TempEnv):
    def setUp(self):
        super().setUp()
        self.buf = keymap.KeyBuffer(lambda: ["fix", "formal", "en"])

    def type(self, text):
        hit = None
        for ch in text:
            code, shift = keymap.CHAR_TO_KEY[ch]
            hit = self.buf.feed(code, 1, shift=shift) or hit
        return hit

    def test_detects_trigger_at_end(self):
        self.assertIsNone(self.type("hey u "))
        self.assertEqual(self.type("?fix"), "fix")
        self.assertEqual(self.buf.text, "hey u ?fix")

    def test_backspace_edits_buffer(self):
        self.type("hello?fi")
        self.buf.feed(K["BACKSPACE"], 1)
        self.buf.feed(K["BACKSPACE"], 1)
        self.assertEqual(self.buf.text, "hello?")
        self.assertEqual(self.type("en"), "en")

    def test_navigation_and_enter_reset(self):
        self.type("abc")
        self.buf.feed(K["ENTER"], 1)
        self.assertEqual(self.buf.text, "")
        self.type("abc")
        self.buf.feed(K["UP"], 1)  # another line: position unknown
        self.assertEqual(self.buf.text, "")

    def test_ctrl_combo_resets(self):
        self.type("abc")
        self.buf.feed(K["V"], 1, ctrl=True)  # a paste: the text is no longer known
        self.assertEqual(self.buf.text, "")

    def test_key_release_and_repeat_ignored_except_repeat_chars(self):
        self.buf.feed(K["A"], 0)
        self.assertEqual(self.buf.text, "")
        self.buf.feed(K["A"], 1)
        self.buf.feed(K["A"], 2)  # autorepeat types again
        self.assertEqual(self.buf.text, "aa")

    def test_unknown_trigger_does_not_fire(self):
        self.assertIsNone(self.type("what?nope"))

    def test_buffer_capped(self):
        self.type("x" * 500)
        self.assertLessEqual(len(self.buf.text), keymap.MAX_BUFFER)


class DeviceDiscoveryTests(TempEnv):
    def test_finds_keyboards_and_pointers(self):
        sample = """I: Bus=0011 Vendor=0001 Product=0001 Version=ab83
N: Name="AT Translated Set 2 keyboard"
H: Handlers=sysrq kbd leds event3
B: EV=120013
B: KEY=402000000 3803078f800d001 feffffdfffefffff fffffffffffffffe

I: Bus=0019 Vendor=0000 Product=0006 Version=0000
N: Name="Video Bus"
H: Handlers=kbd event5
B: EV=3
B: KEY=3e000b00000000 0 0 0

I: Bus=0018 Vendor=06cb Product=ce26 Version=0100
N: Name="SYNA Touchpad"
H: Handlers=mouse1 event7
B: EV=1b
B: KEY=e520 10000 0 0 0 0
"""
        kbds, pointers = listener.parse_devices(sample)
        self.assertEqual(kbds, ["/dev/input/event3"])
        self.assertEqual(pointers, ["/dev/input/event7"])


class EventLoopTests(TempEnv):
    def test_loop_reads_events_and_fires(self):
        r, w = os.pipe()
        fired = []
        stop = threading.Event()
        lst = listener.Listener(lambda: ["fix"], lambda trig, text: fired.append((trig, text)))
        t = threading.Thread(target=lst.loop, args=([r], [], stop), daemon=True)
        t.start()
        def ev(code, value):
            os.write(w, struct.pack(listener.EVENT_FMT, 0, 0, EV_KEY, code, value))
        for ch in "teh?fix":
            code, shift = keymap.CHAR_TO_KEY[ch]
            if shift: ev(K["LEFTSHIFT"], 1)
            ev(code, 1); ev(code, 0)
            if shift: ev(K["LEFTSHIFT"], 0)
        for _ in range(50):
            if fired: break
            time.sleep(0.02)
        stop.set(); os.close(w)
        self.assertEqual(fired, [("fix", "teh?fix")])


class ListenCommandTests(TempEnv):
    def test_listen_without_access_reports_and_exits(self):
        import io, json
        from contextlib import redirect_stdout
        from unittest import mock
        from lekhak import cli
        (self.root / "group").write_text("input:x:992:\n")
        os.environ["LEKHAK_GROUP_FILE"] = str(self.root / "group")
        with mock.patch("lekhak.listener.discover", return_value=(["/dev/input/nope-event99"], [])):
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = cli.main(["listen"])
        self.assertEqual(code, 2)
        buf = io.StringIO()
        with redirect_stdout(buf):
            cli.main(["status"])
        st = json.loads(buf.getvalue())
        self.assertFalse(st["listener"]["running"])
        self.assertIn("input", st["listener"]["error"])


class GroupReexecTests(TempEnv):
    def _run(self, group_line):
        import io
        from contextlib import redirect_stdout
        from unittest import mock
        from lekhak import cli
        (self.root / "group").write_text(group_line)
        os.environ["LEKHAK_GROUP_FILE"] = str(self.root / "group")
        os.environ["USER"] = "sodeep"
        with mock.patch("lekhak.listener.discover", return_value=(["/dev/input/nope-event99"], [])), \
             mock.patch("os.execvp") as ex, redirect_stdout(io.StringIO()):
            code = cli.main(["listen"])
        return code, ex

    def test_reexecs_with_sg_when_added_but_not_relogged(self):
        code, ex = self._run("input:x:992:sodeep\n")
        ex.assert_called_once()
        self.assertEqual(ex.call_args.args[0], "bash")
        script = ex.call_args.args[1][2]
        self.assertIn("newgrp input", script)
        self.assertIn("listen", script)

    def test_no_reexec_when_not_in_group(self):
        code, ex = self._run("input:x:992:\n")
        ex.assert_not_called()
        self.assertEqual(code, 2)

    def test_no_reexec_loop(self):
        os.environ["LEKHAK_SG"] = "1"
        code, ex = self._run("input:x:992:sodeep\n")
        ex.assert_not_called()


class TypedSinceTests(TempEnv):
    def test_reports_text_typed_after_trigger_until_a_click(self):
        lst = listener.Listener(lambda: ["fix"], lambda t, x: None, delay=0)
        def typed(s):
            for ch in s:
                code, shift = keymap.CHAR_TO_KEY[ch]
                if shift: lst.handle(K["LEFTSHIFT"], 1)
                lst.handle(code, 1); lst.handle(code, 0)
                if shift: lst.handle(K["LEFTSHIFT"], 0)
        typed("teh?fix")
        lst.tick()  # the trigger fires once no key follows it
        since = lst.since_trigger()
        self.assertEqual(since(), "")
        typed(" more")
        self.assertEqual(since(), " more")
        lst.handle(0x110, 1, pointer=True)  # left click elsewhere
        self.assertIsNone(since())

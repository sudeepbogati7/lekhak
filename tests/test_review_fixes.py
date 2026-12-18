"""Regression tests for the final-review findings."""
import io, json, os, time
from contextlib import redirect_stdout
from unittest import mock
from tests.helpers import TempEnv
from tests.fakes import install_wayland_fakes, write
from tests.test_cli import run_cli, OK, CliBase
from lekhak import bridge, cli, paths, providers


class TerminalDetectionTests(TempEnv):
    def setUp(self):
        super().setUp()
        os.environ["LEKHAK_DELAY_SCALE"] = "0"

    def test_omarchy_tui_class_is_terminal(self):
        install_wayland_fakes(self, window_class="org.omarchy.btop")
        write(self, "primary.txt", "x")
        cap = bridge.capture()
        self.assertEqual(cap["source"], "terminal")
        self.assertFalse(any(c.startswith("KEY") for c in self.calls()))

    def test_unknown_class_with_pty_child_is_terminal(self):
        install_wayland_fakes(self, window_class="com.example.newterm")
        proc = self.root / "proc"
        (proc / "100" / "task" / "100").mkdir(parents=True)
        (proc / "100" / "task" / "100" / "children").write_text("200 ")
        (proc / "200" / "fd").mkdir(parents=True)
        os.symlink("/dev/pts/7", proc / "200" / "fd" / "0")
        os.environ["LEKHAK_PROC"] = str(proc)
        write(self, "pid.txt", "100")
        self.assertTrue(bridge.is_terminal(bridge.active_window()))

    def test_gui_app_without_pty_is_not_terminal(self):
        install_wayland_fakes(self, window_class="firefox")
        os.environ["LEKHAK_PROC"] = str(self.root / "proc")
        write(self, "pid.txt", "100")
        self.assertFalse(bridge.is_terminal(bridge.active_window()))


class ClipboardPreservationTests(TempEnv):
    def setUp(self):
        super().setUp()
        os.environ["LEKHAK_DELAY_SCALE"] = "0"
        install_wayland_fakes(self)

    def test_capture_restores_image_clipboard(self):
        (self.root / "clip.bin").write_bytes(b"\x89PNG-bytes")
        write(self, "cliptype.txt", "image/png")
        cap = bridge.capture()  # nothing to capture -> clipboard must come back as the image
        self.assertEqual(cap["text"], "")
        self.assertEqual((self.root / "clip.bin").read_bytes(), b"\x89PNG-bytes")
        self.assertEqual((self.root / "cliptype.txt").read_text().strip(), "image/png")

    def test_paste_below_puts_newlines_in_text_and_keeps_result(self):
        bridge.paste("Reply.", "below", restore={"type": "text/plain", "data": "OLD"})
        self.assertNotIn("KEY  Return", self.calls())
        self.assertIn("COPY \n\nReply.".replace("\n", "\n"), "\n".join(self.calls()))
        self.assertEqual((self.root / "clip.txt").read_text(), "Reply.")


class FlowTests(CliBase):
    def _cid(self):
        return json.loads([c for c in self.calls() if c.startswith("SHELL")][-1].split(" ", 4)[4])["id"]

    def test_no_paste_when_selection_changed_in_same_window(self):
        write(self, "clip.txt", "OLD")
        write(self, "selection.txt", "hey u ?fix")
        write(self, "primary.txt", "hey u ?fix")
        def user_clicked_elsewhere(*a, **k):
            write(self, "primary.txt", "some other field text")
            return OK
        with mock.patch("lekhak.router.run", side_effect=user_clicked_elsewhere):
            run_cli("trigger")
        self.assertNotIn("KEY SHIFT Insert", self.calls())
        self.assertEqual((self.root / "clip.txt").read_text(), "Hello.")

    def test_terminal_suffix_still_opens_picker(self):
        install_wayland_fakes(self, window_class="Alacritty")
        write(self, "primary.txt", "ls teh dir ?fix")
        with mock.patch("lekhak.router.run", return_value=OK) as r:
            run_cli("trigger")
        r.assert_not_called()
        self.assertTrue(any(c.startswith("SHELL shell summon") for c in self.calls()))

    def test_summon_failure_restores_clipboard_and_drops_capture(self):
        self.fake("omarchy-shell", 'echo "SHELL $*" >> "$LOG"; echo "Target not found." >&2; exit 1\n')
        write(self, "clip.txt", "OLD")
        write(self, "field.txt", "hey u")
        code, out = run_cli("trigger")
        self.assertFalse(out["ok"])
        self.assertEqual((self.root / "clip.txt").read_text(), "OLD")
        self.assertEqual(list((paths.state_dir() / "captures").glob("*.json")), [])

    def test_old_captures_purged_on_trigger(self):
        d = paths.ensure(paths.state_dir() / "captures")
        old = d / "0123456789abcdef.json"
        old.write_text("{}")
        os.utime(old, (time.time() - 3600, time.time() - 3600))
        write(self, "field.txt", "hey")
        run_cli("trigger")
        self.assertFalse(old.exists())

    def test_preview_after_cancel_does_not_recreate_capture(self):
        write(self, "field.txt", "hey u")
        run_cli("trigger")
        cid = self._cid()
        def cancelled_meanwhile(*a, **k):
            run_cli("cancel", cid)
            return OK
        with mock.patch("lekhak.router.run", side_effect=cancelled_meanwhile):
            run_cli("apply", cid, "fix", "--preview")
        self.assertFalse((paths.state_dir() / "captures" / f"{cid}.json").exists())

    def test_notify_escapes_markup(self):
        self.fake("omarchy-shell", 'echo "Target not found." >&2; exit 1\n')  # no pill: falls back to a toast
        write(self, "field.txt", "hey u ?fix")
        with mock.patch("lekhak.router.run", return_value={"ok": False, "error": 'bad <img src="http://x/t.png"> & co'}):
            run_cli("trigger")
        note = [c for c in self.calls() if c.startswith("NOTIFY") and "bad" in c][0]
        self.assertNotIn("<img", note)
        self.assertIn("&lt;img", note)
        self.assertIn("&amp; co", note)


class CodexLockdownTests(TempEnv):
    def test_codex_argv_locks_down(self):
        self.fake("codex", 'echo "$*" >> "$LOG"; cat > /dev/null; echo \'{"type":"item.completed","item":{"type":"agent_message","text":"ok"}}\'\n')
        providers.complete("codex", "", "S", "u")
        argv = self.calls()[0]
        self.assertIn("--sandbox read-only", argv)
        self.assertIn("-c features.apps=false", argv)
        self.assertIn("-C " + str(paths.state_dir() / "work"), argv)


class BinaryClipboardTests(TempEnv):
    def test_capture_survives_image_that_wont_clear(self):
        # wl-copy --clear raced with the app serving an image; Ctrl+C copied nothing.
        os.environ["LEKHAK_DELAY_SCALE"] = "0"
        install_wayland_fakes(self)
        (self.root / "stuckimg.bin").write_bytes(b"\x89PNG\x00\xff")
        cap = bridge.capture()
        self.assertEqual(cap["text"], "")


class TerminalTagTests(TempEnv):
    def test_window_tagged_terminal_is_terminal(self):
        self.assertTrue(bridge.is_terminal({"class": "com.example.whatever", "pid": 0, "tags": ["terminal*"]}))
        self.assertFalse(bridge.is_terminal({"class": "com.example.whatever", "pid": 0, "tags": ["browser"]}))

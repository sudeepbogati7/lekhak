import io, json, os, stat
from contextlib import redirect_stdout
from unittest import mock
from tests.helpers import TempEnv
from tests.fakes import install_wayland_fakes, write
from lekhak import cli, config, paths


def run_cli(*argv, stdin=""):
    buf = io.StringIO()
    with redirect_stdout(buf), mock.patch("sys.stdin", io.StringIO(stdin)):
        code = cli.main(list(argv))
    out = buf.getvalue().strip()
    return code, (json.loads(out) if out else None)


OK = {"ok": True, "text": "Hello.", "provider": "claude", "model": "haiku", "ms": 10, "notice": None, "mode": "replace"}


class CliBase(TempEnv):
    def setUp(self):
        super().setUp()
        os.environ["LEKHAK_DELAY_SCALE"] = "0"
        install_wayland_fakes(self)
        self.fake("omarchy-shell", 'echo "SHELL $*" >> "$LOG"\n')


class CliTests(CliBase):

    def test_cli_run_no_paste_outputs_json(self):
        with mock.patch("lekhak.router.run", return_value=OK) as r:
            code, out = run_cli("run", "fix", "--no-paste", stdin="helo")
        self.assertEqual(code, 0)
        self.assertEqual(out["text"], "Hello.")
        self.assertEqual(r.call_args.args[2], "helo")
        self.assertFalse(any(c.startswith("KEY") for c in self.calls()))

    def test_cli_run_unknown_trigger(self):
        code, out = run_cli("run", "nope", "--no-paste", stdin="x")
        self.assertEqual(code, 1)
        self.assertFalse(out["ok"])

    def test_cli_keys_add_reads_stdin(self):
        self.fake("secret-tool", 'echo "SECRET $1 $(cat)" >> "$LOG"\n')
        code, out = run_cli("keys", "add", "groq", "Personal", stdin="gsk_abcdWXYZ\n")
        self.assertEqual(code, 0)
        keys = config.load()["providers"]["groq"]["keys"]
        self.assertEqual(len(keys), 1)
        self.assertEqual((keys[0]["name"], keys[0]["hint"], keys[0]["enabled"]), ("Personal", "WXYZ", True))
        self.assertIn("SECRET store gsk_abcdWXYZ", self.calls())
        self.assertNotIn("gsk_abcdWXYZ", (paths.config_dir() / "config.json").read_text())

    def test_cli_keys_remove_and_toggle(self):
        self.fake("secret-tool", 'echo "SECRET $1" >> "$LOG"; cat > /dev/null\n')
        run_cli("keys", "add", "groq", "A", stdin="k1")
        kid = config.load()["providers"]["groq"]["keys"][0]["id"]
        run_cli("keys", "toggle", "groq", kid)
        self.assertFalse(config.load()["providers"]["groq"]["keys"][0]["enabled"])
        run_cli("keys", "remove", "groq", kid)
        self.assertEqual(config.load()["providers"]["groq"]["keys"], [])
        self.assertIn("SECRET clear", self.calls())

    def test_cli_config_set_merges(self):
        code, out = run_cli("config", "set", json.dumps({"provider": "groq", "providers": {"groq": {"models": ["x"]}}}))
        cfg = config.load()
        self.assertEqual(cfg["provider"], "groq")
        self.assertEqual(cfg["providers"]["groq"]["models"], ["x"])
        self.assertIn("openai", cfg["providers"])

    def test_cli_trigger_with_suffix_skips_overlay(self):
        write(self, "field.txt", "hey u ?fix")
        with mock.patch("lekhak.router.run", return_value=OK) as r:
            code, _ = run_cli("trigger")
        self.assertEqual(r.call_args.args[2], "hey u")
        self.assertFalse(any(c.startswith("SHELL shell summon") for c in self.calls()))
        self.assertIn("COPY Hello.", self.calls())
        self.assertIn("KEY SHIFT Insert", self.calls())

    def test_cli_trigger_without_suffix_opens_picker(self):
        write(self, "field.txt", "hey u")
        run_cli("trigger")
        shell = [c for c in self.calls() if c.startswith("SHELL")]
        self.assertEqual(len(shell), 1)
        self.assertTrue(shell[0].startswith("SHELL shell summon sodeep.lekhak "))
        payload = json.loads(shell[0].split(" ", 4)[4])
        self.assertEqual(payload["preview"], "hey u")
        cap = paths.state_dir() / "captures" / f"{payload['id']}.json"
        self.assertEqual(stat.S_IMODE(cap.stat().st_mode), 0o600)

    def test_cli_trigger_empty_notifies(self):
        run_cli("trigger")
        self.assertTrue(any(c.startswith("NOTIFY") and "No text" in c for c in self.calls()))
        self.assertFalse(any(c.startswith("SHELL") for c in self.calls()))

    def test_cli_trigger_paused_does_nothing(self):
        cfg = config.load(); cfg["enabled"] = False; config.save(cfg)
        write(self, "field.txt", "hey")
        run_cli("trigger")
        self.assertFalse(any(c.startswith("KEY") for c in self.calls()))
        self.assertTrue(any("paused" in c for c in self.calls()))

    def test_cli_apply_runs_saved_capture_and_pastes(self):
        write(self, "clip.txt", "OLD")
        write(self, "field.txt", "hey u")
        run_cli("trigger")
        cid = json.loads([c for c in self.calls() if c.startswith("SHELL")][0].split(" ", 4)[4])["id"]
        with mock.patch("lekhak.router.run", return_value=OK) as r:
            code, out = run_cli("apply", cid, "formal")
        self.assertEqual(r.call_args.args[1]["trigger"], "formal")
        self.assertEqual(r.call_args.args[2], "hey u")
        self.assertEqual([c for c in self.calls() if c.startswith("COPY")][-1], "COPY OLD")
        self.assertFalse((paths.state_dir() / "captures" / f"{cid}.json").exists())

    def test_cli_apply_preview_returns_text_without_paste(self):
        write(self, "field.txt", "hey u")
        run_cli("trigger")
        cid = json.loads([c for c in self.calls() if c.startswith("SHELL")][0].split(" ", 4)[4])["id"]
        before = len([c for c in self.calls() if c.startswith("KEY")])
        with mock.patch("lekhak.router.run", return_value=OK):
            code, out = run_cli("apply", cid, "fix", "--preview")
        self.assertEqual(out["text"], "Hello.")
        self.assertEqual(before, len([c for c in self.calls() if c.startswith("KEY")]))
        code, _ = run_cli("paste", cid, stdin="Hello edited.")
        self.assertIn("COPY Hello edited.", self.calls())

    def test_cli_cancel_restores_clipboard(self):
        write(self, "clip.txt", "OLD")
        write(self, "field.txt", "hey u")
        run_cli("trigger")
        cid = json.loads([c for c in self.calls() if c.startswith("SHELL")][0].split(" ", 4)[4])["id"]
        run_cli("cancel", cid)
        self.assertEqual((self.root / "clip.txt").read_text(), "OLD")
        self.assertFalse((paths.state_dir() / "captures" / f"{cid}.json").exists())

    def test_cli_apply_rejects_bad_id(self):
        code, out = run_cli("apply", "../../etc/passwd", "fix")
        self.assertEqual(code, 1)

    def test_cli_status_shape(self):
        code, out = run_cli("status")
        for k in ("enabled", "provider", "providerName", "model", "summary"):
            self.assertIn(k, out)


class PreviewFlowTests(CliBase):
    def _capture(self):
        write(self, "clip.txt", "OLD")
        write(self, "field.txt", "hey u")
        run_cli("trigger")
        return json.loads([c for c in self.calls() if c.startswith("SHELL")][0].split(" ", 4)[4])["id"]

    def test_cli_paste_uses_saved_preview_result(self):
        cid = self._capture()
        with mock.patch("lekhak.router.run", return_value=OK):
            run_cli("apply", cid, "fix", "--preview")
        run_cli("paste", cid, stdin="")
        self.assertIn("COPY Hello.", self.calls())
        self.assertIn("KEY SHIFT Insert", self.calls())

    def test_cli_copy_puts_result_on_clipboard(self):
        cid = self._capture()
        with mock.patch("lekhak.router.run", return_value=OK):
            run_cli("apply", cid, "fix", "--preview")
        n = len([c for c in self.calls() if c.startswith("KEY")])
        run_cli("copy", cid)
        self.assertEqual((self.root / "clip.txt").read_text(), "Hello.")
        self.assertEqual(n, len([c for c in self.calls() if c.startswith("KEY")]))
        self.assertFalse((paths.state_dir() / "captures" / f"{cid}.json").exists())


class FocusSafetyTests(CliBase):
    def test_capture_records_window_address(self):
        from lekhak import bridge
        write(self, "addr.txt", "0x111")
        write(self, "field.txt", "hey")
        self.assertEqual(bridge.capture()["address"], "0x111")

    def test_focus_moved_switches_back_and_replaces(self):
        write(self, "clip.txt", "OLD")
        write(self, "addr.txt", "0x111")
        write(self, "field.txt", "hey u ?fix")
        def switch_window(*a, **k):
            write(self, "addr.txt", "0x999")  # user switched windows while the AI was working
            return OK
        with mock.patch("lekhak.router.run", side_effect=switch_window):
            run_cli("trigger")
        calls = self.calls()
        self.assertIn("FOCUS 0x111", calls)
        self.assertLess(calls.index("FOCUS 0x111"), calls.index("KEY SHIFT Insert"))
        self.assertEqual((self.root / "clip.txt").read_text(), "OLD")  # clipboard restored after replacing


class LogTests(CliBase):
    def test_trigger_logs_metadata_not_text(self):
        write(self, "field.txt", "secret words here")
        run_cli("trigger")
        log = (paths.state_dir() / "lekhak.log").read_text()
        self.assertIn("capture source=field chars=17", log)
        self.assertNotIn("secret", log)

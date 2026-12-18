"""The floating 'working…' pill: shown through the shell, with notifications as the fallback."""
import json, os
from unittest import mock
from tests.helpers import TempEnv
from tests.fakes import install_wayland_fakes, write
from lekhak import auto, hud

OK = {"ok": True, "text": "Hey, you.", "provider": "claude", "model": "haiku", "ms": 5, "notice": None, "mode": "replace"}


def hud_calls(calls):
    out = []
    for c in calls:
        if c.startswith("SHELL sodeep.lekhak hud "):
            out.append(json.loads(c[len("SHELL sodeep.lekhak hud "):]))
    return out


class HudTests(TempEnv):
    def test_working_goes_to_shell_pill(self):
        self.fake("omarchy-shell", 'echo "SHELL $*" >> "$LOG"\n')
        self.assertTrue(hud.working("Fixing grammar"))
        self.assertEqual(hud_calls(self.calls()), [{"phase": "working", "title": "Fixing grammar", "detail": ""}])
        self.assertFalse(any(c.startswith("NOTIFY") for c in self.calls()))

    def test_failed_splits_title_and_detail(self):
        self.fake("omarchy-shell", 'echo "SHELL $*" >> "$LOG"\n')
        hud.failed("Groq's limit is reached. Try again at 14:00.")
        self.assertEqual(hud_calls(self.calls())[0],
                         {"phase": "failed", "title": "Groq's limit is reached", "detail": "Try again at 14:00."})

    def test_falls_back_to_notification_when_shell_missing(self):
        self.fake("notify-send", 'echo "NOTIFY $*" >> "$LOG"\n')
        self.assertFalse(hud.working("Fixing grammar"))
        self.assertTrue(any(c.startswith("NOTIFY") and "Fixing grammar" in c for c in self.calls()))

    def test_falls_back_when_widget_not_loaded(self):
        self.fake("omarchy-shell", 'echo "SHELL $*" >> "$LOG"; echo "Target not found." >&2; exit 1\n')
        self.fake("notify-send", 'echo "NOTIFY $*" >> "$LOG"\n')
        hud.done("Fixed")
        self.assertTrue(any(c.startswith("NOTIFY") for c in self.calls()))


class AutoUsesHudTests(TempEnv):
    def setUp(self):
        super().setUp()
        os.environ["LEKHAK_DELAY_SCALE"] = "0"

    def test_auto_shows_working_then_done(self):
        install_wayland_fakes(self)
        self.fake("omarchy-shell", 'echo "SHELL $*" >> "$LOG"\n')
        write(self, "before.txt", "hey u ?fix")
        with mock.patch("lekhak.router.run", return_value=OK):
            auto.handle("fix", "u ?fix", lambda: 0)
        phases = [h["phase"] for h in hud_calls(self.calls())]
        self.assertEqual(phases, ["working", "done"])
        calls = self.calls()
        working_at = next(i for i, c in enumerate(calls) if '"working"' in c)
        paste_at = calls.index("KEY SHIFT Insert")
        done_at = next(i for i, c in enumerate(calls) if '"done"' in c)
        self.assertLess(working_at, paste_at)
        self.assertLess(paste_at, done_at)

    def test_auto_failure_shows_failed_pill(self):
        install_wayland_fakes(self)
        self.fake("omarchy-shell", 'echo "SHELL $*" >> "$LOG"\n')
        write(self, "before.txt", "hey u ?fix")
        with mock.patch("lekhak.router.run", return_value={"ok": False, "error": "No AI is set up. Open Providers."}):
            auto.handle("fix", "u ?fix", lambda: 0)
        self.assertEqual([h["phase"] for h in hud_calls(self.calls())], ["working", "failed"])

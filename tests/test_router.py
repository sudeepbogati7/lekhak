import time
from unittest import mock
from tests.helpers import TempEnv
from lekhak import config, router, usage
from lekhak.limits import ProviderError


def cfg_with(provider="groq", keys=("a", "b"), models=("m1",)):
    cfg = config.load()
    cfg["provider"] = provider
    cfg["providers"][provider]["keys"] = [{"id": k, "name": k, "enabled": True, "hint": k} for k in keys]
    cfg["providers"][provider]["models"] = list(models)
    return cfg


FIX = {"trigger": "fix", "label": "Fix grammar", "prompt": "Fix it.", "mode": "replace"}


class RouterTests(TempEnv):
    def setUp(self):
        super().setUp()
        # Only the configured API provider is ever "ready": no CLIs on the isolated PATH.
        self.lookup = mock.patch("lekhak.keyring.lookup", side_effect=lambda p, k: f"secret-{k}")
        self.lookup.start()

    def tearDown(self):
        self.lookup.stop()
        super().tearDown()

    def test_router_uses_first_key_and_records_usage(self):
        with mock.patch("lekhak.providers.complete", return_value={"text": "Hello.", "tokensIn": 3, "tokensOut": 1}) as c:
            out = router.run(cfg_with(), FIX, "helo")
        self.assertTrue(out["ok"])
        self.assertEqual(out["text"], "Hello.")
        self.assertEqual((out["provider"], out["model"]), ("groq", "m1"))
        self.assertEqual(c.call_args.kwargs["api_key"], "secret-a")
        self.assertIn("Fix it.", c.call_args.args[2])
        self.assertEqual(usage.summary(7)["runs"], 1)

    def test_router_falls_back_on_limit(self):
        calls = []
        def fake(pid, model, system, user, api_key=None, timeout=60):
            calls.append(api_key)
            if api_key == "secret-a":
                raise ProviderError("limit", "Rate limit", time.time() + 30)
            return {"text": "Hi.", "tokensIn": 1, "tokensOut": 1}
        with mock.patch("lekhak.providers.complete", fake):
            out = router.run(cfg_with(), FIX, "hi")
        self.assertTrue(out["ok"])
        self.assertEqual(calls, ["secret-a", "secret-b"])
        self.assertIn("limit", out["notice"].lower())

    def test_router_skips_resting_pairs(self):
        def limited(pid, model, system, user, api_key=None, timeout=60):
            if api_key == "secret-a":
                raise ProviderError("limit", "Rate limit", time.time() + 300)
            return {"text": "Hi.", "tokensIn": 1, "tokensOut": 1}
        with mock.patch("lekhak.providers.complete", limited):
            router.run(cfg_with(), FIX, "hi")
        seen = []
        def record(pid, model, system, user, api_key=None, timeout=60):
            seen.append(api_key)
            return {"text": "Hi.", "tokensIn": 1, "tokensOut": 1}
        with mock.patch("lekhak.providers.complete", record):
            router.run(cfg_with(), FIX, "hi")
        self.assertEqual(seen, ["secret-b"])

    def test_router_all_limited_reports_soonest_reset(self):
        soon = time.time() + 120
        def fake(pid, model, system, user, api_key=None, timeout=60):
            raise ProviderError("limit", "Rate limit", soon if api_key == "secret-b" else soon + 3600)
        with mock.patch("lekhak.providers.complete", fake):
            out = router.run(cfg_with(), FIX, "hi")
        self.assertFalse(out["ok"])
        self.assertIn("Groq", out["error"])
        self.assertIn(time.strftime("%H:%M", time.localtime(soon)), out["error"])

    def test_router_auth_error_moves_on_and_reports(self):
        with mock.patch("lekhak.providers.complete", side_effect=ProviderError("auth", "Invalid API key")):
            out = router.run(cfg_with(keys=("a",)), FIX, "hi")
        self.assertFalse(out["ok"])
        self.assertIn("key", out["error"].lower())

    def test_router_no_provider_ready(self):
        cfg = config.load()
        cfg["provider"] = "groq"
        out = router.run(cfg, FIX, "hi")
        self.assertFalse(out["ok"])
        self.assertIn("No AI provider", out["error"])

    def test_clean_output_strips_wrappers(self):
        for raw in ['"Hello."', "```\nHello.\n```", "```text\nHello.\n```",
                    "Here is the corrected text:\n\nHello.", "  Hello.  "]:
            self.assertEqual(router.clean_output(raw), "Hello.", raw)
        self.assertEqual(router.clean_output('He said "hi" to me.'), 'He said "hi" to me.')


class UsageTests(TempEnv):
    def test_usage_summary_counts_words_and_top(self):
        usage.record({"label": "Fix grammar", "input": "one two three", "output": "One, two, three.",
                      "tokensIn": 10, "tokensOut": 5, "ms": 1000, "provider": "groq", "model": "m"})
        usage.record({"label": "Fix grammar", "input": "a b", "output": "A b.", "tokensIn": 2, "tokensOut": 1,
                      "ms": 3000, "provider": "groq", "model": "m"})
        usage.record({"label": "Reply", "input": "x", "output": "y", "tokensIn": 1, "tokensOut": 1,
                      "ms": 2000, "provider": "groq", "model": "m"})
        s = usage.summary(7)
        self.assertEqual(s["runs"], 3)
        self.assertEqual(s["words"], 6)
        self.assertEqual((s["tokensIn"], s["tokensOut"]), (13, 7))
        self.assertEqual(s["avgMs"], 2000)
        self.assertEqual(s["top"][0], {"label": "Fix grammar", "count": 2})
        self.assertEqual(len(s["daily"]), 7)
        self.assertEqual(s["daily"][-1]["runs"], 3)
        h = usage.history()
        self.assertEqual(h[0]["label"], "Reply")

    def test_history_capped(self):
        for i in range(60):
            usage.record({"label": "L", "input": "x" * 5000, "output": "y", "tokensIn": 0, "tokensOut": 0, "ms": 1})
        h = usage.history(100)
        self.assertEqual(len(h), 50)
        self.assertEqual(len(h[0]["input"]), 4000)

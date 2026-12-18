import io, json, time, urllib.error
from datetime import datetime
from zoneinfo import ZoneInfo
from unittest import mock
from tests.helpers import TempEnv
from lekhak import providers, limits


class FakeResp(io.BytesIO):
    def __init__(self, body, status=200, headers=None):
        super().__init__(json.dumps(body).encode())
        self.status = status
        self.headers = headers or {}
    def __enter__(self): return self
    def __exit__(self, *a): pass


def http_error(status, body, headers=None):
    return urllib.error.HTTPError("u", status, "err", headers or {}, io.BytesIO(json.dumps(body).encode()))


class DetectTests(TempEnv):
    def test_detect_finds_cli(self):
        self.fake("claude", 'if [ "$1" = --version ]; then echo "2.1.0 (Claude Code)"; '
                            'elif [ "$1" = auth ]; then echo \'{"loggedIn": true, "subscriptionType": "pro"}\'; fi\n')
        by = {p["id"]: p for p in providers.detect()}
        self.assertTrue(by["claude"]["installed"])
        self.assertTrue(by["claude"]["signedIn"])
        self.assertEqual(by["claude"]["version"], "2.1.0")
        self.assertIn("pro", by["claude"]["detail"])
        self.assertFalse(by["codex"]["installed"])
        self.assertEqual(by["groq"]["kind"], "api")

    def test_detect_cli_signed_out(self):
        self.fake("codex", 'if [ "$1" = --version ]; then echo "codex-cli 0.1"; else echo "Not logged in"; exit 1; fi\n')
        by = {p["id"]: p for p in providers.detect()}
        self.assertTrue(by["codex"]["installed"])
        self.assertFalse(by["codex"]["signedIn"])

    def test_detect_counts_enabled_keys(self):
        from lekhak import config
        cfg = config.load()
        cfg["providers"]["groq"]["keys"] = [{"id": "a", "enabled": True}, {"id": "b", "enabled": False}]
        config.save(cfg)
        by = {p["id"]: p for p in providers.detect()}
        self.assertEqual(by["groq"]["keys"], 1)
        self.assertTrue(by["groq"]["signedIn"])


class CompleteCliTests(TempEnv):
    def test_claude_parses_json_result(self):
        self.fake("claude", 'echo "$*" >> "$LOG"; cat >> "$LOG"; '
                            'echo \'{"type":"result","is_error":false,"result":"Hi.","usage":{"input_tokens":5,"output_tokens":2}}\'\n')
        out = providers.complete("claude", "haiku", "SYS", "hello")
        self.assertEqual(out, {"text": "Hi.", "tokensIn": 5, "tokensOut": 2})
        log = "\n".join(self.calls())
        self.assertIn("--system-prompt SYS", log)
        self.assertIn("--model haiku", log)
        self.assertIn("--no-session-persistence", log)
        self.assertIn("hello", log)

    def test_claude_limit_error(self):
        self.fake("claude", 'echo \'{"type":"result","is_error":true,"result":"Claude AI usage limit reached|1900000000"}\'\n')
        with self.assertRaises(limits.ProviderError) as cm:
            providers.complete("claude", "", "S", "u")
        self.assertEqual(cm.exception.kind, "limit")
        self.assertEqual(cm.exception.reset_at, 1900000000)

    def test_codex_parses_jsonl(self):
        self.fake("codex", 'cat > /dev/null; echo \'{"type":"thread.started"}\'; '
                           'echo \'{"type":"item.completed","item":{"type":"agent_message","text":"Done."}}\'; '
                           'echo \'{"type":"turn.completed","usage":{"input_tokens":7,"output_tokens":3}}\'\n')
        self.assertEqual(providers.complete("codex", "", "S", "u"), {"text": "Done.", "tokensIn": 7, "tokensOut": 3})

    def test_missing_cli_is_other_error(self):
        with self.assertRaises(limits.ProviderError) as cm:
            providers.complete("claude", "", "S", "u")
        self.assertEqual(cm.exception.kind, "other")


class CompleteHttpTests(TempEnv):
    def test_openai_compatible_request_shape(self):
        seen = {}
        def fake_urlopen(req, timeout=0):
            seen["url"] = req.full_url
            seen["auth"] = req.get_header("Authorization")
            seen["body"] = json.loads(req.data)
            return FakeResp({"choices": [{"message": {"content": "Ok."}}], "usage": {"prompt_tokens": 9, "completion_tokens": 1}})
        with mock.patch("urllib.request.urlopen", fake_urlopen):
            out = providers.complete("groq", "llama-3.1-8b-instant", "SYS", "hi", api_key="gsk")
        self.assertEqual(seen["url"], "https://api.groq.com/openai/v1/chat/completions")
        self.assertEqual(seen["auth"], "Bearer gsk")
        self.assertEqual(seen["body"]["model"], "llama-3.1-8b-instant")
        self.assertEqual(seen["body"]["messages"], [{"role": "system", "content": "SYS"}, {"role": "user", "content": "hi"}])
        self.assertEqual(out, {"text": "Ok.", "tokensIn": 9, "tokensOut": 1})

    def test_gemini_request_and_parse(self):
        seen = {}
        def fake_urlopen(req, timeout=0):
            seen["url"] = req.full_url
            seen["key"] = req.get_header("X-goog-api-key")
            return FakeResp({"candidates": [{"content": {"parts": [{"text": "Yo."}]}}],
                             "usageMetadata": {"promptTokenCount": 4, "candidatesTokenCount": 2}})
        with mock.patch("urllib.request.urlopen", fake_urlopen):
            out = providers.complete("gemini", "gemini-2.5-flash", "S", "u", api_key="AIza")
        self.assertTrue(seen["url"].endswith("/models/gemini-2.5-flash:generateContent"))
        self.assertEqual(seen["key"], "AIza")
        self.assertEqual(out["text"], "Yo.")

    def test_gemini_429_daily_reset_pacific(self):
        body = {"error": {"code": 429, "message": "Quota exceeded for metric: generate_content_free_tier_requests, limit: 20, per day"}}
        with mock.patch("urllib.request.urlopen", side_effect=http_error(429, body)):
            with self.assertRaises(limits.ProviderError) as cm:
                providers.complete("gemini", "m", "S", "u", api_key="k")
        e = cm.exception
        self.assertEqual(e.kind, "limit")
        reset = datetime.fromtimestamp(e.reset_at, ZoneInfo("America/Los_Angeles"))
        self.assertEqual((reset.hour, reset.minute), (0, 0))
        self.assertGreater(e.reset_at, time.time())

    def test_groq_retry_after(self):
        with mock.patch("urllib.request.urlopen", side_effect=http_error(429, {"error": {"message": "Rate limit"}}, {"retry-after": "12"})):
            with self.assertRaises(limits.ProviderError) as cm:
                providers.complete("groq", "m", "S", "u", api_key="k")
        self.assertAlmostEqual(cm.exception.reset_at, time.time() + 12, delta=2)

    def test_401_is_auth(self):
        with mock.patch("urllib.request.urlopen", side_effect=http_error(401, {"error": {"message": "Invalid API key"}})):
            with self.assertRaises(limits.ProviderError) as cm:
                providers.complete("openai", "m", "S", "u", api_key="k")
        self.assertEqual(cm.exception.kind, "auth")

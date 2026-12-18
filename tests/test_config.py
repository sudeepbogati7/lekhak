import json, os
from tests.helpers import TempEnv
from lekhak import config, keyring, paths


class ConfigTests(TempEnv):
    def test_load_creates_defaults(self):
        cfg = config.load()
        self.assertEqual(len(cfg["templates"]), 11)
        self.assertTrue(cfg["enabled"])
        self.assertEqual(cfg["provider"], "claude")
        self.assertTrue((paths.config_dir() / "config.json").exists())

    def test_save_roundtrip(self):
        cfg = config.load()
        cfg["provider"] = "groq"
        config.save(cfg)
        self.assertEqual(config.load()["provider"], "groq")
        mode = os.stat(paths.config_dir() / "config.json").st_mode & 0o777
        self.assertEqual(mode, 0o600)

    def test_load_merges_new_default_keys(self):
        d = paths.config_dir()
        d.mkdir(parents=True)
        (d / "config.json").write_text(json.dumps({"provider": "openai"}))
        cfg = config.load()
        self.assertEqual(cfg["provider"], "openai")
        self.assertIs(cfg["preview"], False)
        self.assertIn("groq", cfg["providers"])

    def test_split_trigger(self):
        cfg = config.load()
        text, t = config.split_trigger(cfg, "hey u ?fix")
        self.assertEqual(text, "hey u")
        self.assertEqual(t["trigger"], "fix")
        self.assertEqual(config.split_trigger(cfg, "what?"), ("what?", None))
        for tp in cfg["templates"]:
            if tp["trigger"] == "formal":
                tp["enabled"] = False
        self.assertEqual(config.split_trigger(cfg, "hi ?formal"), ("hi ?formal", None))

    def test_find_template(self):
        cfg = config.load()
        self.assertEqual(config.find_template(cfg, "en")["label"], "Translate to English")
        self.assertIsNone(config.find_template(cfg, "nope"))


class KeyringTests(TempEnv):
    def test_keyring_uses_argv_and_stdin(self):
        self.fake("secret-tool", 'echo "ARGS $*" >> "$LOG"; if [ "$1" = store ]; then echo "STDIN $(cat)" >> "$LOG"; fi; if [ "$1" = lookup ]; then printf sk-123; fi\n')
        keyring.store("groq", "k1", "sk-123")
        self.assertEqual(keyring.lookup("groq", "k1"), "sk-123")
        keyring.clear("groq", "k1")
        log = self.calls()
        self.assertIn("ARGS store --label Lekhak groq k1 app lekhak provider groq key-id k1", log)
        self.assertIn("STDIN sk-123", log)
        self.assertFalse(any("sk-123" in l for l in log if l.startswith("ARGS")))
        self.assertIn("ARGS clear app lekhak provider groq key-id k1", log)

    def test_lookup_missing_returns_none(self):
        self.fake("secret-tool", "exit 1\n")
        self.assertIsNone(keyring.lookup("groq", "nope"))


class PromptTemplateTests(TempEnv):
    def test_prompt_template_exists(self):
        from lekhak import config
        cfg = config.load()
        t = config.find_template(cfg, "prompt")
        self.assertEqual(t["label"], "Improve prompt")
        self.assertEqual(t["mode"], "replace")
        self.assertIn("prompt", t["prompt"].lower())
        self.assertEqual(config.split_trigger(cfg, "make me a todo app ?prompt")[1]["trigger"], "prompt")

    def test_existing_config_gets_new_builtin_once(self):
        import json
        from lekhak import config, paths
        old = [dict(t, enabled=True) for t in config.DEFAULT_TEMPLATES if t["trigger"] != "prompt"]
        paths.write_private(paths.config_dir() / "config.json", json.dumps({"templates": old}))
        cfg = config.load()
        self.assertIsNotNone(config.find_template(cfg, "prompt"))
        # the user deletes it: it must not come back
        cfg["templates"] = [t for t in cfg["templates"] if t["trigger"] != "prompt"]
        config.save(cfg)
        self.assertIsNone(config.find_template(config.load(), "prompt"))

    def test_hud_labels(self):
        from lekhak import hud
        self.assertEqual(hud.working_title({"trigger": "prompt"}), "Improving the prompt")
        self.assertEqual(hud.done_title({"trigger": "prompt"}), "Prompt improved")

import re
import copy, json
from . import paths

PROVIDER_IDS = ["claude", "codex", "gemini-cli", "gemini", "groq", "openai", "openrouter"]

DEFAULT_MODELS = {
    "claude": ["haiku"],
    "codex": [""],
    "gemini-cli": [""],
    "gemini": ["gemini-2.5-flash-lite", "gemini-2.5-flash"],
    "groq": ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"],
    "openai": ["gpt-4.1-mini"],
    "openrouter": ["openrouter/auto"],
}

DEFAULT_TEMPLATES = [
    {"trigger": "fix", "label": "Fix grammar", "mode": "replace",
     "prompt": "Fix spelling, grammar and punctuation. Keep the wording, tone and language otherwise unchanged."},
    {"trigger": "rewrite", "label": "Rewrite", "mode": "replace",
     "prompt": "Rewrite the text so it reads more clearly, keeping its meaning and tone."},
    {"trigger": "formal", "label": "Make formal", "mode": "replace",
     "prompt": "Rewrite the text in a polite, professional tone."},
    {"trigger": "casual", "label": "Make casual", "mode": "replace",
     "prompt": "Rewrite the text in a relaxed, friendly tone."},
    {"trigger": "short", "label": "Shorten", "mode": "replace",
     "prompt": "Make the text shorter without losing anything important."},
    {"trigger": "bullets", "label": "Bullet points", "mode": "replace",
     "prompt": "Turn the text into a concise bulleted list using '- ' bullets."},
    {"trigger": "ask", "label": "Ask", "mode": "replace",
     "prompt": "Answer the question or do what the text asks. Be concise."},
    {"trigger": "reply", "label": "Reply", "mode": "below",
     "prompt": "The text is a message I received. Write a short, friendly reply to it."},
    {"trigger": "explain", "label": "Explain", "mode": "below",
     "prompt": "Explain the text simply in two or three sentences."},
    {"trigger": "en", "label": "Translate to English", "mode": "replace",
     "prompt": "Translate the text to natural English."},
    {"trigger": "prompt", "label": "Improve prompt", "mode": "replace",
     "prompt": "The text is a rough prompt I am about to send to an AI assistant. Rewrite it as a clear, specific, "
               "well-organised prompt: state the goal, the relevant context, any constraints, and what the answer "
               "should look like. Keep every detail and intention I gave; don't invent requirements I didn't imply; "
               "keep it as short as clarity allows. Don't answer or carry out the prompt: return only the improved "
               "prompt, written in my voice."},
]

# Built-ins that existed before new ones were added, so existing configs gain later additions exactly once.
LEGACY_TRIGGERS = ["fix", "rewrite", "formal", "casual", "short", "bullets", "ask", "reply", "explain", "en"]


def defaults() -> dict:
    return {
        "enabled": True,
        "provider": "claude",
        "preview": False,
        "autoTrigger": True,
        "providers": {p: {"models": list(DEFAULT_MODELS[p]), "keys": []} for p in PROVIDER_IDS},
        "templates": [dict(t, enabled=True) for t in DEFAULT_TEMPLATES],
        "knownTemplates": [t["trigger"] for t in DEFAULT_TEMPLATES],
    }


def _path():
    return paths.config_dir() / "config.json"


def _merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load() -> dict:
    try:
        stored = json.loads(_path().read_text())
        if not isinstance(stored, dict):
            stored = {}
    except (OSError, ValueError):
        stored = None
    cfg = _merge(defaults(), stored or {})
    changed = stored is None
    if stored and isinstance(stored.get("templates"), list):
        known = stored.get("knownTemplates") or LEGACY_TRIGGERS
        have = {t.get("trigger") for t in cfg["templates"] if isinstance(t, dict)}
        for t in DEFAULT_TEMPLATES:
            if t["trigger"] not in known and t["trigger"] not in have:
                cfg["templates"].append(dict(t, enabled=True))
                changed = True
        if set(known) != {t["trigger"] for t in DEFAULT_TEMPLATES}:
            cfg["knownTemplates"] = sorted(set(known) | {t["trigger"] for t in DEFAULT_TEMPLATES})
            changed = True
    if changed:
        save(cfg)
    return cfg


def save(cfg: dict) -> None:
    paths.write_private(_path(), json.dumps(cfg, indent=2))


def find_template(cfg: dict, trigger: str):
    want = (trigger or "").lower()
    for t in cfg.get("templates", []):
        if str(t.get("trigger", "")).lower() == want:
            return t
    return None


MAX_INSTRUCTION = 300
# '?(anything)' or '?template(extra)' at the very end of the text.
SPEC_AT_END = re.compile(r"\?([A-Za-z0-9-]*)\(([^()\n]{1,%d})\)$" % MAX_INSTRUCTION)
_REPLY_WORDS = ("reply", "respond", "answer", "write back", "write a reply", "draft a reply")


def resolve(cfg: dict, spec: str):
    """Turn what follows '?' into a template: 'fix', '(make it rhyme)' or 'formal(mention Friday)'.
    Returns None when nothing enabled matches."""
    spec = (spec or "").strip()
    m = re.fullmatch(r"([A-Za-z0-9-]*)\(([^()\n]*)\)", spec)
    if not m:
        t = find_template(cfg, spec) if spec and spec.replace("-", "").isalnum() else None
        return t if t and t.get("enabled", True) else None
    name, extra = m.group(1), " ".join(m.group(2).split())[:MAX_INSTRUCTION]
    if not extra:
        return None
    if not name:
        below = extra.lower().startswith(_REPLY_WORDS)
        return {"trigger": "custom", "label": "Custom instruction", "mode": "below" if below else "replace",
                "prompt": extra, "enabled": True}
    t = find_template(cfg, name)
    if not t or not t.get("enabled", True):
        return None
    return dict(t, prompt=f"{t.get('prompt', '')} Also follow this instruction from me: {extra}")


def split_trigger(cfg: dict, text: str):
    """'hey u ?fix' -> ('hey u', fix-template); also '?(instruction)' and '?fix(extra)'.
    Only enabled templates match."""
    stripped = text.rstrip()
    m = SPEC_AT_END.search(stripped)
    if m:
        t = resolve(cfg, stripped[m.start() + 1:])
        return (stripped[:m.start()].rstrip(), t) if t else (text, None)
    idx = stripped.rfind("?")
    if idx < 0:
        return text, None
    t = resolve(cfg, stripped[idx + 1:])
    if not t:
        return text, None
    return stripped[:idx].rstrip(), t

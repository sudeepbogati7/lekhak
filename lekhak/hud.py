"""The floating pill (ui/Hud.qml) that shows Lekhak working, then a check or the error. Falls back to a
desktop notification when the shell or the bar widget isn't there to draw it."""
import json, subprocess

PLUGIN_ID = "sodeep.lekhak"

WORKING = {"fix": "Fixing grammar", "rewrite": "Rewriting", "formal": "Making it formal", "casual": "Making it casual",
           "short": "Shortening", "bullets": "Making bullet points", "ask": "Thinking", "reply": "Writing a reply",
           "explain": "Explaining", "en": "Translating to English",
           "prompt": "Improving the prompt", "custom": "Working on it"}
DONE = {"fix": "Fixed", "rewrite": "Rewritten", "formal": "Made formal", "casual": "Made casual", "short": "Shortened",
        "bullets": "Bullet points ready", "ask": "Answered", "reply": "Reply written", "explain": "Explained",
        "en": "Translated", "prompt": "Prompt improved", "custom": "Done"}


def working_title(template: dict) -> str:
    return WORKING.get(template.get("trigger", ""), template.get("label", "Working"))


def done_title(template: dict) -> str:
    return DONE.get(template.get("trigger", ""), f"{template.get('label', 'Done')}: done")


def split(message: str) -> tuple[str, str]:
    """'Limit reached. Try at 14:00.' -> bold title + detail line (same rule as Inkwell)."""
    m = message.strip()
    i = m.find(". ")
    if 0 <= i < 70:
        return m[:i], m[i + 2:].strip()
    if len(m) <= 60:
        return (m[:-1] if m.endswith(".") else m), ""
    return "Couldn't finish", m


def _send(phase: str, title: str, detail: str = "") -> bool:
    payload = json.dumps({"phase": phase, "title": title, "detail": detail})
    try:
        r = subprocess.run(["omarchy-shell", PLUGIN_ID, "hud", payload], capture_output=True, text=True,
                           timeout=3, stdin=subprocess.DEVNULL)
        return r.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _fallback(text: str, urgency: str, timeout_ms: int | None) -> None:
    from .cli import _notify
    _notify(text, urgency=urgency, timeout_ms=timeout_ms)


def working(title: str) -> bool:
    if _send("working", title):
        return True
    _fallback(f"{title}…", "low", None)
    return False


def done(title: str) -> bool:
    if _send("done", title):
        return True
    _fallback(f"{title}.", "low", 1200)
    return False


def failed(message: str) -> bool:
    title, detail = split(message)
    if _send("failed", title, detail):
        return True
    _fallback(message, "critical", 8000)
    return False


def info(message: str) -> bool:
    """A finished-but-not-replaced outcome (result copied instead, provider switched…): an orange pill."""
    title, detail = split(message)
    if _send("notice", title, detail):
        return True
    _fallback(message, "normal", 6000)
    return False


def hide() -> None:
    _send("hidden", "")

"""What happens after '?trigger' is typed: grab the text before it, fix it, put the result in its place."""
import time
from . import bridge, config, hud, router

HUGE_CHARS, HUGE_LINES = 3000, 30


def _strip_trigger(text: str, trigger: str) -> str:
    t = text.rstrip()
    suffix = "?" + trigger
    return t[: -len(suffix)].rstrip() if t.endswith(suffix) else t


def _select(mode: str) -> str:
    if mode == "before":
        bridge._shortcut("CTRL SHIFT", "Home")
    else:
        bridge._shortcut("SHIFT", "Home")
    return bridge._copy_now()


def handle(trigger: str, typed: str, generation, since=None) -> dict | None:
    """since(): text typed after the trigger while the AI worked, or None if the user clicked/moved away."""
    from .cli import _log  # cli imports this module for `lekhak listen`
    cfg = config.load()
    if not cfg.get("enabled", True) or not cfg.get("autoTrigger", True):
        return None
    template = config.find_template(cfg, trigger)
    if not template or not template.get("enabled", True):
        return None
    gen0 = generation()
    win = bridge.active_window()
    terminal = bridge.is_terminal(win)
    old = bridge.read_clipboard()

    mode, text = "typed", typed
    if not terminal:
        copied = _select("before")
        sel = "before"
        if copied and (len(copied) > HUGE_CHARS or copied.count("\n") > HUGE_LINES):
            bridge._shortcut("", "Right")
            copied = _select("line")
            sel = "line"
        if copied:
            bridge._shortcut("", "Right")  # deselect while the AI works, so typing can't wipe the text
        if copied.rstrip().endswith("?" + trigger):
            mode, text = sel, copied
    _log(f"auto trigger={trigger} mode={mode} chars={len(text)} window={win['class']}")

    source = _strip_trigger(text, trigger)
    if not source.strip():
        bridge.set_clipboard(old)
        return None
    hud.working(hud.working_title(template))
    result = router.run(cfg, template, source)
    _log(f"run template={trigger} ok={bool(result.get('ok'))} provider={result.get('provider', '-')}")
    if not result.get("ok"):
        bridge.set_clipboard(old)
        hud.failed(result.get("error", "Something went wrong."))
        return result

    out = result["text"]
    if terminal:
        out = " ".join(out.splitlines())  # never let a newline run a command

    def give_up(reason):
        # Only when the original text can't be found any more: never paste over something else.
        _log(f"auto outcome=copied reason={reason!r}")
        bridge.set_clipboard(out)
        hud.info(f"Copied instead. {reason[0].upper() + reason[1:]}, so the result is on your clipboard.")
        return result

    if bridge.active_window()["address"] != win["address"]:
        bridge.focus_window(win["address"])  # bring the original window back and replace there
        if bridge.active_window()["address"] != win["address"]:
            return give_up("that window is gone")

    if mode in ("before", "line"):
        cur = _select(mode)
        if not cur or cur == text:
            payload = out
        elif cur.startswith(text):
            payload = out + cur[len(text):]  # keep what was typed after the trigger
        elif text in cur:
            i = cur.rfind(text)
            payload = cur[:i] + out + cur[i + len(text):]
        else:
            bridge._shortcut("", "Right")
            return give_up("the text was changed while the AI worked")
        bridge.set_clipboard(payload)
        bridge._sleep(0.05)
        bridge._shortcut("SHIFT", "Insert")
    else:
        extra = ""
        if generation() != gen0:
            extra = since() if since else None
            if extra is None:
                return give_up("you clicked or moved the cursor while the AI worked")
        bridge._run(["wtype"] + ["-k", "BackSpace"] * (len(typed) + len(extra)))
        bridge._sleep(0.05)
        out = out + extra
        bridge.set_clipboard(out)
        bridge._sleep(0.05)
        if terminal:
            bridge._shortcut("CTRL SHIFT", "V")
        else:
            bridge._shortcut("SHIFT", "Insert")
    bridge._sleep(0.3)
    bridge.set_clipboard(old)
    _log(f"auto outcome=replaced mode={mode}")
    if result.get("notice"):
        hud.info(result["notice"])
    else:
        hud.done(hud.done_title(template))
    return result

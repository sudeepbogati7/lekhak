"""`lekhak` command line: everything the QML and the hotkey need, as JSON."""
import argparse, json, os, re, secrets, subprocess, sys, time
from . import bridge, config, hud, keyring, paths, providers, router, usage

PLUGIN_ID = "sodeep.lekhak"
MAX_TEXT = 20000
_ID = re.compile(r"^[0-9a-f]{16}$")


def _out(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False))


# ---------- notifications ----------

def _notify(body: str, urgency: str = "normal", timeout_ms: int | None = None, replace: bool = True) -> None:
    id_file = paths.state_dir() / "notify-id"
    argv = ["notify-send", "-a", "Lekhak", "-u", urgency, "-p"]
    if timeout_ms is not None:
        argv += ["-t", str(timeout_ms)]
    try:
        old = id_file.read_text().strip() if replace else ""
    except OSError:
        old = ""
    if old.isdigit():
        argv += ["-r", old]
    safe = body.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")  # toasts render markup
    argv += ["Lekhak", safe]
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=5, stdin=subprocess.DEVNULL)
        nid = r.stdout.strip()
        if nid.isdigit():
            paths.write_private(id_file, nid)
    except (OSError, subprocess.TimeoutExpired):
        pass


def _log(event: str) -> None:
    """Metadata-only event log (never the user's text), capped at ~200 lines."""
    path = paths.state_dir() / "lekhak.log"
    try:
        lines = path.read_text().splitlines()[-199:]
    except OSError:
        lines = []
    lines.append(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {event}")
    paths.write_private(path, "\n".join(lines) + "\n")


def _working_label(template: dict) -> str:
    return f"{template.get('label', 'Working')}…"


# ---------- captures ----------

def _cap_path(cid: str):
    return paths.state_dir() / "captures" / f"{cid}.json"


def _save_capture(cap: dict) -> str:
    cid = secrets.token_hex(8)
    paths.write_private(_cap_path(cid), json.dumps(cap))
    return cid


def _load_capture(cid: str):
    if not _ID.match(cid or ""):
        return None
    try:
        return json.loads(_cap_path(cid).read_text())
    except (OSError, ValueError):
        return None


def _purge_captures(max_age: float = 600) -> None:
    """Captures hold the previous clipboard; never let them linger."""
    d = paths.state_dir() / "captures"
    cutoff = time.time() - max_age
    try:
        for f in d.glob("*.json"):
            if f.stat().st_mtime < cutoff:
                f.unlink()
    except OSError:
        pass


def _drop_capture(cid: str) -> None:
    try:
        _cap_path(cid).unlink()
    except OSError:
        pass


# ---------- core flow ----------

def _deliver(result: dict, cap: dict, template: dict) -> None:
    """Paste (or copy, in terminals) a successful result and report it."""
    if cap.get("source") == "terminal":
        bridge.set_clipboard(result["text"])
        hud.info(f"{hud.done_title(template)}. Copied to the clipboard: paste it with Ctrl+Shift+V.")
        return
    moved = cap.get("address") and bridge.active_window()["address"] != cap["address"]
    if moved and bridge.focus_window(cap["address"]):
        # You switched windows while the AI worked: go back and replace there.
        moved = bridge.active_window()["address"] != cap["address"]
    if not moved and cap.get("primaryMatch"):
        # Same window, but the selection we captured must still be there (not another tab/field).
        moved = bridge.read_primary().strip() != str(cap.get("orig", cap.get("text", ""))).strip()
    if moved:
        # Focus moved while the AI worked: pasting now would land in the wrong place.
        bridge.set_clipboard(result["text"])
        hud.info("Copied instead. The window or selection changed, so the result is on your clipboard.")
        return
    bridge.paste(result["text"], result.get("mode") or template.get("mode", "replace"), restore=cap.get("clip"))
    if result.get("notice"):
        hud.info(result["notice"])
    elif (result.get("mode") or template.get("mode")) == "below":
        hud.done(f"{hud.done_title(template)}, added below")
    else:
        hud.done(hud.done_title(template))


def _run_on_capture(cfg, cap, template, preview=False):
    hud.working(hud.working_title(template))
    result = router.run(cfg, template, cap["text"])
    _log(f"run template={template.get('trigger')} ok={bool(result.get('ok'))} provider={result.get('provider', '-')}"
         + ("" if result.get("ok") else f" error={result.get('error', '')[:120]!r}"))
    if not result.get("ok"):
        if cap.get("source") != "terminal":
            bridge.set_clipboard(cap.get("clip"))
        hud.failed(result.get("error", "Something went wrong."))
        return result
    if not preview:
        _deliver(result, cap, template)
    else:
        hud.hide()
    return result


def cmd_trigger(args) -> int:
    cfg = config.load()
    if not cfg.get("enabled", True):
        _notify("Lekhak is paused. Turn it on from the bar.", timeout_ms=3000)
        return 0
    _purge_captures()
    bridge._sleep(0.25)  # let the user release Super+Alt before we press keys
    cap = bridge.capture()
    cap["orig"] = cap["text"]
    text = cap["text"]
    _log(f"capture source={cap['source'] or 'none'} chars={len(text)} window={cap.get('window', '')}")
    if not text.strip():
        _notify("No text to work on. Select some text or click into a text field.", timeout_ms=4000)
        return 0
    if len(text) > MAX_TEXT:
        bridge.set_clipboard(cap.get("clip"))
        _notify(f"That's too much text ({len(text)} characters; the limit is {MAX_TEXT}).", timeout_ms=5000)
        return 0
    stripped, template = config.split_trigger(cfg, text)
    # Terminal text comes from the primary selection, which may be stale: always confirm in the picker.
    if template and cap["source"] != "terminal":
        cap["text"] = stripped
        result = _run_on_capture(cfg, cap, template)
        _out(result)
        return 0 if result.get("ok") else 1
    cid = _save_capture(cap)
    payload = json.dumps({"id": cid, "preview": text.strip()[:200], "source": cap["source"]}, ensure_ascii=False)
    try:
        r = subprocess.run(["omarchy-shell", "shell", "summon", PLUGIN_ID, payload], capture_output=True, text=True,
                           timeout=5, stdin=subprocess.DEVNULL)
        summoned = r.returncode == 0 and "not found" not in (r.stdout + r.stderr).lower()
    except (OSError, subprocess.TimeoutExpired):
        summoned = False
    if not summoned:
        _drop_capture(cid)
        if cap["source"] != "terminal":
            bridge.set_clipboard(cap.get("clip"))
        _log("summon failed")
        _notify("Couldn't open the Lekhak picker. Is the Omarchy shell running and Lekhak enabled?", timeout_ms=6000)
        _out({"ok": False, "error": "picker unavailable"})
        return 1
    _out({"ok": True, "id": cid})
    return 0


def cmd_apply(args) -> int:
    cap = _load_capture(args.id)
    if cap is None:
        _out({"ok": False, "error": "That text is no longer available. Press the hotkey again."})
        return 1
    cfg = config.load()
    template = config.resolve(cfg, args.trigger)
    if not template:
        _out({"ok": False, "error": f"No template '{args.trigger}'"})
        return 1
    bridge._sleep(0.15)  # the picker has just closed; let focus return to the app
    result = _run_on_capture(cfg, cap, template, preview=args.preview)
    if not args.preview or not result.get("ok"):
        _drop_capture(args.id)
    elif _cap_path(args.id).exists():  # not cancelled while the AI was working
        cap["result"], cap["mode"] = result["text"], result.get("mode", "replace")
        paths.write_private(_cap_path(args.id), json.dumps(cap))
    _out(result)
    return 0 if result.get("ok") else 1


def cmd_paste(args) -> int:
    cap = _load_capture(args.id)
    if cap is None:
        _out({"ok": False, "error": "That text is no longer available."})
        return 1
    text = "" if sys.stdin is None or sys.stdin.isatty() else sys.stdin.read()
    text = text or cap.get("result", "")
    if not text:
        _out({"ok": False, "error": "Nothing to paste."})
        return 1
    mode = args.mode or cap.get("mode", "replace")
    bridge._sleep(0.15)
    _deliver({"text": text, "mode": mode}, cap, {"label": "Lekhak", "mode": mode})
    _drop_capture(args.id)
    _out({"ok": True})
    return 0


def cmd_copy(args) -> int:
    cap = _load_capture(args.id)
    if cap is None or not cap.get("result"):
        _out({"ok": False, "error": "Nothing to copy."})
        return 1
    bridge.set_clipboard(cap["result"])
    _drop_capture(args.id)
    _notify("Copied to the clipboard.", urgency="low", timeout_ms=1500)
    _out({"ok": True})
    return 0


def cmd_cancel(args) -> int:
    cap = _load_capture(args.id)
    if cap is not None:
        if cap.get("source") != "terminal":
            bridge.set_clipboard(cap.get("clip"))
        _drop_capture(args.id)
    _out({"ok": True})
    return 0


def cmd_run(args) -> int:
    cfg = config.load()
    template = config.resolve(cfg, args.trigger)
    if not template:
        _out({"ok": False, "error": f"No template '{args.trigger}'"})
        return 1
    text = sys.stdin.read()
    result = router.run(cfg, template, text, provider=args.provider)
    if result.get("ok") and not args.no_paste:
        bridge.paste(result["text"], template.get("mode", "replace"))
    _out(result)
    return 0 if result.get("ok") else 1


# ---------- dashboard data ----------

def _active_model(cfg):
    models = cfg["providers"].get(cfg["provider"], {}).get("models") or [""]
    return models[0]


def _listen_state_path():
    return paths.state_dir() / "listen.json"


def listener_state() -> dict:
    try:
        st = json.loads(_listen_state_path().read_text())
    except (OSError, ValueError):
        return {"running": False, "error": "The typed-trigger listener isn't running."}
    pid = int(st.get("pid") or 0)
    alive = False
    if pid > 0:
        try:
            os.kill(pid, 0)
            alive = True
        except OSError:
            alive = False
    st["running"] = bool(st.get("running")) and alive
    return st


def _in_input_group_file() -> bool:
    import getpass
    try:
        user = os.environ.get("USER") or getpass.getuser()
    except (KeyError, OSError):
        return False
    if not user:
        return False
    try:
        with open(os.environ.get("LEKHAK_GROUP_FILE", "/etc/group")) as f:
            for line in f:
                parts = line.strip().split(":")
                if len(parts) >= 4 and parts[0] == "input":
                    return user in [m for m in parts[3].split(",") if m]
    except OSError:
        pass
    return False


def cmd_listen(args) -> int:
    """Long-running: watch the keyboard for typed ?triggers (systemd user service lekhak-listen)."""
    import threading
    from . import auto, listener
    state = _listen_state_path()
    kbds, pointers = listener.discover()
    kfds, errors = listener.open_devices(kbds)
    if not kfds and _in_input_group_file() and not os.environ.get("LEKHAK_SG"):
        # Added to `input` but this session predates it: pick the group up now instead of needing a logout.
        import shlex
        os.environ["LEKHAK_SG"] = "1"
        exe = os.path.realpath(sys.argv[0]) if sys.argv and sys.argv[0].endswith("lekhak") else \
            str(paths.Path(__file__).resolve().parent.parent / "bin" / "lekhak")
        _log("listen: re-exec with newgrp input")
        script = f"exec newgrp input <<'LEKHAK'\nexec {shlex.join([exe, 'listen'])}\nLEKHAK\n"
        try:
            os.execvp("bash", ["bash", "-c", script])
        except OSError:
            pass  # fall through to the "no access" report
    if not kfds:
        msg = ("No keyboard access. Run: sudo usermod -aG input $USER  — then log out and back in. "
               "(Being in the input group lets programs you run read the keyboard.)")
        paths.write_private(state, json.dumps({"running": False, "pid": os.getpid(), "error": msg, "detail": errors[:3]}))
        _log("listen: no keyboard access")
        _out({"ok": False, "error": msg})
        return 2
    pfds, _ = listener.open_devices(pointers)
    busy = threading.Lock()

    def triggers():
        cfg = config.load()
        if not cfg.get("enabled", True) or not cfg.get("autoTrigger", True):
            return []
        return [str(t["trigger"]).lower() for t in cfg.get("templates", []) if t.get("enabled", True)]

    cache = {"t": 0.0, "v": []}

    def cached_triggers():
        now = time.monotonic()
        if now - cache["t"] > 2:
            cache["t"], cache["v"] = now, triggers()
        return cache["v"]

    lst = None

    def fire(trigger, text):
        if not busy.acquire(blocking=False):
            return
        since = lst.since_trigger()
        def work():
            try:
                auto.handle(trigger, text, lambda: lst.generation, since=since)
            except Exception as e:  # never let one failure kill the listener
                _log(f"auto error {type(e).__name__}")
            finally:
                busy.release()
        threading.Thread(target=work, daemon=True).start()

    lst = listener.Listener(cached_triggers, fire, paste_source=bridge.clipboard_text)
    paths.write_private(state, json.dumps({"running": True, "pid": os.getpid(), "keyboards": len(kfds), "error": ""}))
    _log(f"listen: watching {len(kfds)} keyboard(s), {len(pfds)} pointer(s)")
    stop = threading.Event()
    try:
        while True:
            left = lst.loop(kfds, pfds, stop)
            if not [fd for fd in left if fd in kfds]:  # keyboard unplugged: rescan
                time.sleep(2)
                kbds, pointers = listener.discover()
                kfds, _ = listener.open_devices(kbds)
                pfds, _ = listener.open_devices(pointers)
                if not kfds:
                    time.sleep(5)
    except KeyboardInterrupt:
        return 0
    finally:
        try:
            paths.write_private(state, json.dumps({"running": False, "pid": os.getpid(), "error": "stopped"}))
        except OSError:
            pass


def cmd_status(args) -> int:
    cfg = config.load()
    pid = cfg.get("provider", "claude")
    pc = cfg["providers"].get(pid, {})
    if pid in providers.CLI:
        ready = bool(providers.which(pid))
    else:
        ready = any(k.get("enabled", True) for k in pc.get("keys", []))
    _out({"enabled": cfg.get("enabled", True), "provider": pid, "providerName": providers.NAMES.get(pid, pid),
          "model": _active_model(cfg) or "default", "ready": ready,
          "keys": len([k for k in pc.get("keys", []) if k.get("enabled", True)]),
          "preview": cfg.get("preview", False),
          "autoTrigger": cfg.get("autoTrigger", True), "listener": listener_state(),
          "summary": usage.summary(7), "history": usage.history(5)})
    return 0


def cmd_stats(args) -> int:
    _out(usage.summary(None if args.days == "all" else int(args.days)))
    return 0


def cmd_history(args) -> int:
    _out({"history": usage.history(args.limit)})
    return 0


def cmd_detect(args) -> int:
    _out({"providers": providers.detect()})
    return 0


def cmd_config(args) -> int:
    cfg = config.load()
    if args.action == "set":
        try:
            patch = json.loads(args.json)
        except ValueError:
            _out({"ok": False, "error": "Invalid JSON"})
            return 1
        if not isinstance(patch, dict):
            _out({"ok": False, "error": "Expected an object"})
            return 1
        cfg = config._merge(cfg, patch)
        config.save(cfg)
    _out(cfg)
    return 0


def cmd_keys(args) -> int:
    cfg = config.load()
    if args.provider not in providers.OPENAI_BASE and args.provider != "gemini":
        _out({"ok": False, "error": f"{args.provider} doesn't use API keys"})
        return 1
    keys = cfg["providers"][args.provider].setdefault("keys", [])
    if args.action == "add":
        secret = sys.stdin.read().strip()
        if not secret or len(secret) > 512 or any(c.isspace() for c in secret):
            _out({"ok": False, "error": "That doesn't look like an API key."})
            return 1
        kid = secrets.token_hex(4)
        try:
            keyring.store(args.provider, kid, secret)
        except (OSError, subprocess.SubprocessError) as e:
            _out({"ok": False, "error": f"Couldn't save the key to the keyring: {e}"})
            return 1
        name = (args.name or f"Key {len(keys) + 1}")[:40]
        keys.append({"id": kid, "name": name, "enabled": True, "hint": secret[-4:]})
    else:
        match = [k for k in keys if k.get("id") == args.name]
        if not match:
            _out({"ok": False, "error": "No such key"})
            return 1
        if args.action == "remove":
            keyring.clear(args.provider, args.name)
            keys.remove(match[0])
        elif args.action == "toggle":
            match[0]["enabled"] = not match[0].get("enabled", True)
    config.save(cfg)
    _out({"ok": True, "keys": keys})
    return 0


def cmd_test(args) -> int:
    cfg = config.load()
    tmpl = config.find_template(cfg, "fix") or config.DEFAULT_TEMPLATES[0]
    started = time.monotonic()
    result = router.run(cfg, tmpl, "this are a test of lekhak", provider=args.provider)
    result["seconds"] = round(time.monotonic() - started, 1)
    _out(result)
    return 0 if result.get("ok") else 1


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="lekhak", description="AI writing help for Omarchy")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("trigger").set_defaults(fn=cmd_trigger)
    a = sub.add_parser("apply"); a.add_argument("id"); a.add_argument("trigger"); a.add_argument("--preview", action="store_true"); a.set_defaults(fn=cmd_apply)
    a = sub.add_parser("paste"); a.add_argument("id"); a.add_argument("--mode", choices=["replace", "below"]); a.set_defaults(fn=cmd_paste)
    a = sub.add_parser("copy"); a.add_argument("id"); a.set_defaults(fn=cmd_copy)
    a = sub.add_parser("cancel"); a.add_argument("id"); a.set_defaults(fn=cmd_cancel)
    a = sub.add_parser("run"); a.add_argument("trigger"); a.add_argument("--provider"); a.add_argument("--no-paste", action="store_true"); a.set_defaults(fn=cmd_run)
    sub.add_parser("status").set_defaults(fn=cmd_status)
    sub.add_parser("listen").set_defaults(fn=cmd_listen)
    a = sub.add_parser("stats"); a.add_argument("--days", default="7"); a.set_defaults(fn=cmd_stats)
    a = sub.add_parser("history"); a.add_argument("--limit", type=int, default=20); a.set_defaults(fn=cmd_history)
    sub.add_parser("detect").set_defaults(fn=cmd_detect)
    a = sub.add_parser("config"); a.add_argument("action", choices=["get", "set"]); a.add_argument("json", nargs="?", default="{}"); a.set_defaults(fn=cmd_config)
    a = sub.add_parser("keys"); a.add_argument("action", choices=["add", "remove", "toggle"]); a.add_argument("provider"); a.add_argument("name", nargs="?"); a.set_defaults(fn=cmd_keys)
    a = sub.add_parser("test"); a.add_argument("provider", nargs="?"); a.set_defaults(fn=cmd_test)
    args = p.parse_args(argv)
    try:
        return args.fn(args)
    except KeyboardInterrupt:
        return 130

"""Provider detection and one-shot completions (CLI subscriptions and HTTP APIs)."""
import json, os, re, shutil, subprocess, urllib.error, urllib.request
from pathlib import Path
from . import config, paths
from .limits import ProviderError, parse_cli, parse_http

NAMES = {"claude": "Claude Code", "codex": "Codex", "gemini-cli": "Gemini CLI", "gemini": "Gemini",
         "groq": "Groq", "openai": "OpenAI", "openrouter": "OpenRouter"}
CLI = {"claude": "claude", "codex": "codex", "gemini-cli": "gemini"}
OPENAI_BASE = {"groq": "https://api.groq.com/openai/v1", "openai": "https://api.openai.com/v1",
               "openrouter": "https://openrouter.ai/api/v1"}
GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"
MAX_BODY = 1 << 20


def _env() -> dict:
    home = Path.home()
    extra = [home / ".local/state/omarchy/agent-accounts/bin", home / ".local/bin", home / ".claude/local",
             home / ".local/share/mise/shims", home / ".bun/bin", home / ".npm-global/bin", Path("/usr/local/bin")]
    env = dict(os.environ)
    parts = env.get("PATH", "").split(":")
    env["PATH"] = ":".join(parts + [str(p) for p in extra if str(p) not in parts])
    env.pop("CLAUDECODE", None)  # let claude run headless even when launched from a Claude session
    return env


def which(pid: str):
    return shutil.which(CLI[pid], path=_env()["PATH"])


def _run(argv, stdin=None, timeout=20.0):
    work = paths.ensure(paths.state_dir() / "work")
    kw = {"input": stdin} if stdin is not None else {"stdin": subprocess.DEVNULL}
    return subprocess.run(argv, text=True, capture_output=True, timeout=timeout, cwd=work, env=_env(), **kw)


def _detect_cli(pid: str) -> dict:
    info = {"id": pid, "name": NAMES[pid], "kind": "cli", "installed": False, "signedIn": None,
            "version": None, "detail": "", "keys": 0}
    exe = which(pid)
    if not exe:
        info["detail"] = "Not installed"
        return info
    info["installed"] = True
    try:
        v = _run([exe, "--version"], timeout=10).stdout
        m = re.search(r"\d+\.\d+(?:\.\d+)?", v)
        info["version"] = m.group(0) if m else None
    except (OSError, subprocess.TimeoutExpired):
        pass
    try:
        if pid == "claude":
            r = _run([exe, "auth", "status"], timeout=15)
            try:
                d = json.loads(r.stdout)
                info["signedIn"] = bool(d.get("loggedIn"))
                plan = d.get("subscriptionType") or d.get("authMethod") or ""
                info["detail"] = f"Claude {plan} plan" if info["signedIn"] and plan else ""
            except ValueError:
                info["signedIn"] = r.returncode == 0
        elif pid == "codex":
            r = _run([exe, "login", "status"], timeout=15)
            info["signedIn"] = r.returncode == 0
            info["detail"] = r.stdout.strip().splitlines()[0][:80] if r.returncode == 0 and r.stdout.strip() else ""
        else:
            info["signedIn"] = None  # gemini CLI has no status command; tried at run time
    except (OSError, subprocess.TimeoutExpired):
        info["signedIn"] = None
    if info["signedIn"] is False:
        info["detail"] = "Sign-in needed"
    return info


def detect() -> list:
    cfg = config.load()
    out = [_detect_cli(p) for p in ("claude", "codex", "gemini-cli")]
    for pid in ("gemini", "groq", "openai", "openrouter"):
        keys = [k for k in cfg["providers"].get(pid, {}).get("keys", []) if k.get("enabled", True)]
        out.append({"id": pid, "name": NAMES[pid], "kind": "api", "installed": True, "signedIn": bool(keys),
                    "version": None, "detail": "", "keys": len(keys)})
    return out


# ---------- completions ----------

def complete(provider_id: str, model: str, system: str, user: str, api_key: str | None = None,
             timeout: float = 60) -> dict:
    if provider_id in CLI:
        return _complete_cli(provider_id, model, system, user, timeout)
    if provider_id == "gemini":
        return _complete_gemini(model, system, user, api_key, timeout)
    if provider_id in OPENAI_BASE:
        return _complete_openai(provider_id, model, system, user, api_key, timeout)
    raise ProviderError("other", f"Unknown provider {provider_id}")


def _complete_cli(pid, model, system, user, timeout):
    exe = which(pid)
    if not exe:
        raise ProviderError("other", f"{NAMES[pid]} is not installed")
    if pid == "claude":
        argv = [exe, "-p", "--output-format", "json", "--system-prompt", system, "--tools", "",
                "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence"]
        argv += ["--model", model] if model else []
        stdin = user
    elif pid == "codex":
        work = str(paths.ensure(paths.state_dir() / "work"))
        argv = [exe, "exec", "--json", "--skip-git-repo-check", "--sandbox", "read-only", "--ephemeral",
                "-C", work, "-c", "features.apps=false", "-c", "features.browser_use=false",
                "-c", "features.in_app_browser=false"]
        argv += ["-m", model] if model else []
        argv += ["-"]
        stdin = f"{system}\n\n---\n{user}"
    else:
        argv = [exe, "-p", f"{system}\n\n---\n{user}"] + (["-m", model] if model else [])
        stdin = None
    try:
        r = _run(argv, stdin=stdin, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ProviderError("network", f"{NAMES[pid]} took longer than {int(timeout)}s")
    except OSError as e:
        raise ProviderError("other", str(e))
    if pid == "claude":
        return _parse_claude(r)
    if pid == "codex":
        return _parse_codex(r)
    if r.returncode != 0 or not r.stdout.strip():
        raise parse_cli(pid, r.stderr or r.stdout)
    return {"text": r.stdout.strip(), "tokensIn": 0, "tokensOut": 0}


def _parse_claude(r):
    try:
        d = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        raise parse_cli("claude", r.stderr or r.stdout or "Claude Code returned nothing")
    if d.get("is_error") or d.get("subtype") not in (None, "success"):
        raise parse_cli("claude", str(d.get("result") or r.stderr or "Claude Code failed"))
    u = d.get("usage") or {}
    tin = int(u.get("input_tokens", 0)) + int(u.get("cache_creation_input_tokens", 0)) + int(u.get("cache_read_input_tokens", 0))
    return {"text": str(d.get("result", "")).strip(), "tokensIn": tin, "tokensOut": int(u.get("output_tokens", 0))}


def _parse_codex(r):
    text, tin, tout, err = None, 0, 0, None
    for line in r.stdout.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        t = ev.get("type")
        item = ev.get("item") or {}
        if t == "item.completed" and item.get("type") == "agent_message":
            text = item.get("text", "")
        elif t == "turn.completed":
            u = ev.get("usage") or {}
            tin, tout = int(u.get("input_tokens", 0)), int(u.get("output_tokens", 0))
        elif t in ("error", "turn.failed"):
            err = ev.get("message") or (ev.get("error") or {}).get("message") or str(ev)
    if text is None:
        raise parse_cli("codex", err or r.stderr or "Codex returned nothing")
    return {"text": text.strip(), "tokensIn": tin, "tokensOut": tout}


def _post(provider, url, headers, payload, timeout):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": "lekhak/0.1", **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(MAX_BODY + 1)
    except urllib.error.HTTPError as e:
        try:
            body = e.read(MAX_BODY).decode("utf-8", "replace") if e.fp else ""
        finally:
            e.close()
        raise parse_http(provider, e.code, e.headers, body)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ProviderError("network", f"Couldn't reach {NAMES[provider]}: {getattr(e, 'reason', e)}")
    if len(raw) > MAX_BODY:
        raise ProviderError("other", "Response too large")
    try:
        return json.loads(raw)
    except ValueError:
        raise ProviderError("other", "Unreadable response")


def _complete_openai(pid, model, system, user, key, timeout):
    if not key:
        raise ProviderError("auth", f"No {NAMES[pid]} API key")
    d = _post(pid, OPENAI_BASE[pid] + "/chat/completions", {"Authorization": f"Bearer {key}"},
              {"model": model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
               "temperature": 0.3}, timeout)
    try:
        text = d["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError):
        raise ProviderError("other", "Unexpected response")
    u = d.get("usage") or {}
    return {"text": text.strip(), "tokensIn": int(u.get("prompt_tokens", 0)), "tokensOut": int(u.get("completion_tokens", 0))}


def _complete_gemini(model, system, user, key, timeout):
    if not key:
        raise ProviderError("auth", "No Gemini API key")
    d = _post("gemini", f"{GEMINI_BASE}/models/{model}:generateContent", {"x-goog-api-key": key},
              {"systemInstruction": {"parts": [{"text": system}]},
               "contents": [{"role": "user", "parts": [{"text": user}]}],
               "generationConfig": {"temperature": 0.3}}, timeout)
    try:
        text = "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"])
    except (KeyError, IndexError, TypeError):
        raise ProviderError("other", "Gemini returned no text (blocked or empty)")
    u = d.get("usageMetadata") or {}
    return {"text": text.strip(), "tokensIn": int(u.get("promptTokenCount", 0)), "tokensOut": int(u.get("candidatesTokenCount", 0))}

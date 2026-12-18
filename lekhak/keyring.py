"""API keys live only in the desktop keyring (libsecret via secret-tool)."""
import os, subprocess


def _exe():
    return os.environ.get("LEKHAK_SECRET_TOOL", "secret-tool")


def _attrs(provider, key_id):
    return ["app", "lekhak", "provider", provider, "key-id", key_id]


def store(provider: str, key_id: str, secret: str) -> None:
    subprocess.run([_exe(), "store", "--label", f"Lekhak {provider} {key_id}", *_attrs(provider, key_id)],
                   input=secret, text=True, check=True, capture_output=True, timeout=15)


def lookup(provider: str, key_id: str):
    try:
        r = subprocess.run([_exe(), "lookup", *_attrs(provider, key_id)],
                           text=True, capture_output=True, timeout=15, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def clear(provider: str, key_id: str) -> None:
    try:
        subprocess.run([_exe(), "clear", *_attrs(provider, key_id)], capture_output=True, timeout=15,
                       stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        pass

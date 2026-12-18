import os
from pathlib import Path


def _dir(override: str, xdg: str, fallback: str) -> Path:
    if os.environ.get(override):
        return Path(os.environ[override])
    base = os.environ.get(xdg) or str(Path.home() / fallback)
    return Path(base) / "lekhak"


def config_dir() -> Path:
    return _dir("LEKHAK_CONFIG_DIR", "XDG_CONFIG_HOME", ".config")


def state_dir() -> Path:
    return _dir("LEKHAK_STATE_DIR", "XDG_STATE_HOME", ".local/state")


def ensure(p: Path) -> Path:
    p.mkdir(parents=True, exist_ok=True, mode=0o700)
    return p


def write_private(path: Path, text: str) -> None:
    """Atomic write with 0600 permissions."""
    ensure(path.parent)
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(text)
    os.replace(tmp, path)

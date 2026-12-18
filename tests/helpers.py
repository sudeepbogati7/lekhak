import os, stat, tempfile, unittest
from pathlib import Path


class TempEnv(unittest.TestCase):
    """Gives each test isolated config/state dirs and a scratch bin dir on PATH."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.log = self.root / "calls.log"
        self._old_env = dict(os.environ)
        os.environ["LEKHAK_CONFIG_DIR"] = str(self.root / "config")
        os.environ["LEKHAK_STATE_DIR"] = str(self.root / "state")
        sysbin = self.root / "sys"
        sysbin.mkdir()
        for tool in ("cat", "sleep", "printf", "head", "tr", "cp", "rm", "touch", "sed"):
            (sysbin / tool).symlink_to(f"/usr/bin/{tool}")
        os.environ["PATH"] = f"{self.bin}:{sysbin}"
        os.environ["LOG"] = str(self.log)
        os.environ["HOME"] = str(self.root)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._old_env)
        self._tmp.cleanup()

    def fake(self, name, script):
        """Create an executable bash script `name` in the scratch bin dir."""
        p = self.bin / name
        p.write_text("#!/bin/bash\n" + script)
        p.chmod(p.stat().st_mode | stat.S_IEXEC)
        return p

    def calls(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

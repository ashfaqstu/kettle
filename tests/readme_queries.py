"""Run every `relate ...` one-liner from README.md against data/home (checks the README is true)."""
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
relate = shutil.which("relate") or os.path.expandvars(r"%LOCALAPPDATA%\Programs\relate\relate.exe")
cmds = [l.strip() for l in (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
        if l.strip().startswith("relate --read-only")]
bad = 0
for c in cmds:
    args = shlex.split(c)[1:]
    r = subprocess.run([relate, "--max-rows", "8", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    print(">", c[:110])
    print(r.stdout[-1500:] if r.returncode == 0 else "FAILED: " + r.stderr[-600:])
    bad += r.returncode != 0
sys.exit(bad)

"""Build an isolated Python and frontend workspace for local verification."""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix="opsdesk-check-") as temp:
    work = Path(temp)
    python = work / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    subprocess.run([sys.executable, "-m", "venv", work / "venv"], check=True)
    subprocess.run(
        [python, "-m", "pip", "install", "-r", root / "backend/requirements.txt"],
        check=True,
    )
    subprocess.run([python, "-m", "pip", "check"], check=True)
    front = work / "frontend"
    shutil.copytree(
        root / "frontend",
        front,
        ignore=shutil.ignore_patterns(
            "node_modules", "dist", "test-results", "playwright-report", ".env*"
        ),
    )
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if not npm:
        raise SystemExit("Install Node.js and npm.")
    install = "ci" if (front / "package-lock.json").exists() else "install"
    subprocess.run([npm, install], cwd=front, check=True)
    subprocess.run(
        [python, root / "backend/verify_local.py", front],
        cwd=root / "backend",
        check=True,
    )

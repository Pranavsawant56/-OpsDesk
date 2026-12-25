"""Run isolated XAMPP tests and frontend verification."""

import os
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

from dotenv import dotenv_values

backend = Path(__file__).resolve().parent
frontend = Path(sys.argv[1]) if len(sys.argv) > 1 else backend.parent / "frontend"
npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
if not npm:
    raise SystemExit("Install Node.js and npm.")
browser_password = secrets.token_hex(20)


def run(*args):
    subprocess.run(
        [npm, *args],
        cwd=frontend,
        check=True,
        env={**os.environ, "BROWSER_TEST_PASSWORD": browser_password},
    )


run("test")
run("run", "build")
if not (backend / ".env.accounts").exists():
    raise SystemExit("Run Start-OpsDesk.cmd once to provision the XAMPP test account.")
env = {
    **os.environ,
    "OPSDESK_RECOVERY_TEST": "1",
    "DB_HOST": "127.0.0.1",
    "TEST_DB_PASSWORD": dotenv_values(backend / ".env.accounts")["opsdesk_test"],
    "BROWSER_TEST_PASSWORD": browser_password,
}


subprocess.run(
    [sys.executable, "-m", "pytest", "tests", "-q"], cwd=backend, env=env, check=True
)
run("exec", "--", "playwright", "install", "chromium")
server = subprocess.Popen([sys.executable, "browser_test.py"], cwd=backend, env=env)
try:
    for _ in range(60):
        if server.poll() is not None:
            raise SystemExit("Browser backend failed.")
        try:
            with urlopen(
                "http://127.0.0.1:5001/api/test-schema", timeout=1
            ) as response:
                if b"opsdesk_test" in response.read():
                    break
        except OSError:
            time.sleep(0.5)
    else:
        raise SystemExit("Browser test backend did not become ready.")
    run("run", "e2e")
finally:
    server.terminate()
    server.wait()

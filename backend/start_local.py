"""Run both local services and verify the browser's path to the API."""

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import ProxyHandler, build_opener

BACK = Path(__file__).resolve().parent
ROOT = BACK.parent
FRONT = ROOT / "frontend"
LOG = ROOT / "startup.log"
SITE = "http://localhost:5173"
VITE = "http://127.0.0.1:5173"
API = "http://127.0.0.1:5000"
http = build_opener(ProxyHandler({}))


def report(message):
    print(message, flush=True)
    with LOG.open("a", encoding="utf-8") as log:
        print(message, file=log)


def run(step, args, directory):
    report(step)
    with LOG.open("ab") as log:
        result = subprocess.run(
            args, cwd=directory, stdout=log, stderr=subprocess.STDOUT
        )
    if result.returncode:
        raise RuntimeError(f"{step} failed. Check startup.log for details.")


def check_bind(service, port):
    """Check the requested Windows listener without connecting to a stopped service."""
    host = "127.0.0.1"
    report(f"Checking {service} bind on {host}:{port}")
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            probe.bind((host, port))
    except OSError as error:
        raise RuntimeError(
            f"{service} cannot bind {host}:{port}: {error}. "
            "Check for an existing listener or Windows port restriction."
        ) from error


def ready(service, url, check, processes, timeout=45):
    deadline = time.monotonic() + timeout
    reason = "No response"
    while time.monotonic() < deadline:
        for name, process in processes.items():
            if process.poll() is not None:
                raise RuntimeError(
                    f"{name} exited before startup completed. See startup.log."
                )
        try:
            try:
                response = http.open(url, timeout=2)
            except HTTPError as error:
                response = error
            with response:
                if check(response.status, response.read()):
                    report(f"{service} ready at {url}")
                    return
                reason = f"Unexpected HTTP {response.status}"
        except (OSError, ValueError, AttributeError) as error:
            reason = str(error)
        time.sleep(0.4)
    raise RuntimeError(f"{service} failed to respond correctly at {url}. {reason}")


def main():
    if sys.version_info < (3, 11):
        raise RuntimeError("Install Python 3.11 or newer.")
    npm, node = shutil.which("npm.cmd"), shutil.which("node.exe")
    if not node or not npm:
        raise RuntimeError("Install Node.js 22.12 or newer with npm.")
    report(f"Python {sys.version.split()[0]} at {sys.executable}")
    run("Checking Node.js", [node, "--version"], FRONT)
    run("Checking npm", [npm, "--version"], FRONT)
    check_bind("Flask", 5000)
    check_bind("Vite", 5173)
    run(
        "Installing Python dependencies",
        [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"],
        BACK,
    )
    run("Verifying Python dependencies", [sys.executable, "-m", "pip", "check"], BACK)
    run(
        "Installing frontend dependencies",
        [npm, "install", "--include=dev", "--no-audit", "--no-fund"],
        FRONT,
    )
    run(
        "Verifying local Vite",
        [node, "node_modules/vite/bin/vite.js", "--version"],
        FRONT,
    )
    report(
        "Connecting to MariaDB at 127.0.0.1:3306/opsdesk. Enter your administrator email and password if prompted."
    )
    # Preserve a real terminal for hidden password input. Never redirect credentials.
    if subprocess.call([sys.executable, "setup_local.py"], cwd=BACK):
        raise RuntimeError(
            "Database setup failed. See the message above this line in the console."
        )
    processes = {}
    with LOG.open("ab") as log:

        def launch(name, args, cwd):
            report("Starting " + name)
            processes[name] = subprocess.Popen(
                args,
                cwd=cwd,
                stdout=log,
                stderr=subprocess.STDOUT,
                env={**os.environ, "OPSDESK_E2E": "0", "FLASK_DEBUG": "0"},
            )

        try:
            launch(
                "Flask",
                [
                    sys.executable,
                    "-m",
                    "flask",
                    "--app",
                    "app",
                    "run",
                    "--no-reload",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "5000",
                ],
                BACK,
            )
            ready(
                "Database API",
                API + "/health/ready",
                lambda code, b: code == 200 and json.loads(b).get("ready") is True,
                processes,
            )
            launch(
                "Vite",
                [
                    node,
                    "node_modules/vite/bin/vite.js",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "5173",
                    "--strictPort",
                ],
                FRONT,
            )
            ready(
                "Frontend",
                VITE,
                lambda code, b: code == 200 and b"root" in b and b"OpsDesk" in b,
                processes,
            )
            ready(
                "React entry point",
                VITE + "/src/main.tsx",
                lambda code, b: (
                    code == 200 and b"createRoot" in b and b"react-dom" in b
                ),
                processes,
            )
            # Without cookies, a functioning protected endpoint must return JSON 401.
            ready(
                "API proxy",
                VITE + "/api/auth/me",
                lambda code, b: (
                    code == 401
                    and json.loads(b).get("error", {}).get("code") == "UNAUTHORIZED"
                ),
                processes,
            )
            report(
                f"Open {SITE} (IPv4: {VITE}) and keep this window running. Press Ctrl+C to stop."
            )
            webbrowser.open(SITE)
            while True:
                for name, process in processes.items():
                    if process.poll() is not None:
                        raise RuntimeError(f"{name} stopped. Check startup.log.")
                time.sleep(1)
        finally:
            for process in processes.values():
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        report("OpsDesk stopped.")
    except Exception as exc:
        report(f"Startup failed: {exc}")
        sys.exit(1)

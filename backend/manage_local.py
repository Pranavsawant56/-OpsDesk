"""Manage installed OpsDesk services on Windows. Never install or change schema."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, build_opener

BACK = Path(__file__).resolve().parent
FRONT = BACK.parent / "frontend"
STATE = BACK / "instance" / "manager"
URL = {"backend": "http://127.0.0.1:5000", "frontend": "http://127.0.0.1:5173"}
HTTP = build_opener(ProxyHandler({}))


def request(url):
    try:
        response = HTTP.open(url, timeout=3)
    except HTTPError as response_error:
        response = response_error
    except URLError as error:
        if isinstance(error.reason, ConnectionRefusedError):
            raise ConnectionRefusedError(url) from error
        raise RuntimeError(f"Cannot check {url}: {error.reason}") from error
    with response:
        return response.status, response.read(1048576)


def probe(service):
    """Only a refused connection means the server is absent."""
    url = URL[service]
    try:
        code, body = request(url + ("/health/live" if service == "backend" else "/"))
    except ConnectionRefusedError:
        return False
    if service == "frontend":
        if code != 200 or b"OpsDesk" not in body or b"/src/main.tsx" not in body:
            raise RuntimeError(f"Unexpected site at {url}. Leaving it untouched.")
        code, body = request(url + "/src/main.tsx")
        if code != 200 or b"createRoot" not in body:
            raise RuntimeError("Vite cannot serve the React entry point.")
    else:
        if code != 200 or json.loads(body).get("live") is not True:
            raise RuntimeError(f"Unexpected API at {url}. Leaving it untouched.")
        code, body = request(url + "/health/ready")
        if code != 200 or json.loads(body).get("ready") is not True:
            raise RuntimeError(
                "Backend is live but database readiness failed. Check XAMPP MySQL."
            )
        check_auth(url)
    return True


def check_auth(url):
    code, body = request(url + "/api/auth/me")
    if code != 401 or json.loads(body).get("error", {}).get("code") != "UNAUTHORIZED":
        raise RuntimeError(f"Unexpected unauthenticated response at {url}/api/auth/me")


def lock(service):
    """Windows releases this lock when the owning worker exits, even after a crash."""
    import msvcrt

    STATE.mkdir(parents=True, exist_ok=True)
    handle = (STATE / f"{service}.lock").open("a+b")
    handle.seek(0)
    try:
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    except PermissionError:
        handle.close()
        return None
    return handle


def managed(service):
    handle = lock(service)
    if handle is None:
        return True
    handle.close()
    return False


def signal_path(service):
    return STATE / f"{service}.stop"


def worker(service):
    handle = lock(service)
    if handle is None:
        return
    with handle:
        stop = signal_path(service)
        stop.unlink(missing_ok=True)
        if probe(service):
            return
        if service == "backend":
            from app import create_app
            from werkzeug.serving import make_server

            # Serve the installed Flask application directly, without a reloader.
            with make_server("127.0.0.1", 5000, create_app(), threaded=True) as server:
                server.timeout = 0.4
                while not stop.exists():
                    server.handle_request()
        else:
            node = shutil.which("node.exe") or str(
                Path(os.environ["ProgramFiles"]) / "nodejs" / "node.exe"
            )
            cmd = [
                node,
                "node_modules/vite/bin/vite.js",
                "--host",
                "127.0.0.1",
                "--port",
                "5173",
                "--strictPort",
            ]
            child = subprocess.Popen(
                cmd,
                cwd=FRONT,
                stdin=subprocess.PIPE,
                env={**os.environ, "OPSDESK_E2E": "0"},
            )
            try:
                while not stop.exists():
                    if child.poll() is not None:
                        raise RuntimeError(f"Vite exited with code {child.returncode}")
                    time.sleep(0.4)
            finally:
                child.stdin.close()
                try:
                    child.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    # The handle belongs only to the Node child created above.
                    child.terminate()
                    child.wait(timeout=5)


def start(service):
    if probe(service):
        print(f"Reusing {service} at {URL[service]}")
        return
    process = None
    if not managed(service):
        if service == "backend" and not (BACK / ".env").is_file():
            raise RuntimeError(
                "Missing backend/.env. Startup will not create credentials."
            )
        if (
            service == "frontend"
            and not (FRONT / "node_modules/vite/bin/vite.js").is_file()
        ):
            raise RuntimeError("Missing local Vite installation.")
        log = STATE / f"{service}.log"
        print(f"Starting {service}. Log: {log}")
        with log.open("ab") as output:
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-u",
                    str(Path(__file__).resolve()),
                    "_worker",
                    service,
                ],
                cwd=BACK,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        if probe(service):
            print(f"{service} ready at {URL[service]}")
            return
        if process and process.poll() is not None:
            break
        time.sleep(0.5)
    raise RuntimeError(f"{service} did not start. Check {STATE / (service + '.log')}")


def stop(service):
    if not managed(service):
        print(f"No managed {service}. External processes left untouched.")
        return
    signal_path(service).touch()
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if not managed(service):
            print(f"Stopped managed {service}.")
            return
        time.sleep(0.25)
    raise RuntimeError(f"{service} has not stopped. No process was forcibly stopped.")


def main(action):
    if action in ("stop", "restart"):
        for service in reversed(URL):
            stop(service)
        if action == "stop":
            return 0
    if action in ("start", "restart"):
        for service in URL:
            start(service)
    else:
        healthy = True
        for service, url in URL.items():
            try:
                running = probe(service)
                healthy &= running
                state = "managed" if managed(service) else "external"
                print(f"{service} {url}: {state if running else 'offline'}")
            except (OSError, RuntimeError, ValueError) as error:
                print(f"{service}: {error}")
                healthy = False
        if not healthy:
            return 1
    check_auth(URL["frontend"])
    print(f"Database ready. API proxy verified. Open {URL['frontend']}")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action",
        nargs="?",
        default="start",
        choices=["start", "status", "stop", "restart", "_worker"],
    )
    parser.add_argument("service", nargs="?", choices=list(URL))
    args = parser.parse_args()
    if os.name != "nt":
        parser.error("Use the Windows virtual environment via opsdesk.cmd.")
    if args.action == "_worker" and args.service:
        worker(args.service)
    elif args.action == "_worker" or args.service:
        parser.error("Invalid service argument")
    else:
        try:
            sys.exit(main(args.action))
        except (OSError, RuntimeError, ValueError) as error:
            sys.exit(f"OpsDesk: {error}")

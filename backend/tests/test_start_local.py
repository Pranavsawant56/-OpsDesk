from io import BytesIO
from unittest.mock import MagicMock, Mock, call
from urllib.error import HTTPError

import pytest
import start_local as start


@pytest.fixture
def launcher(monkeypatch, tmp_path):
    monkeypatch.setattr(start, "LOG", tmp_path / "startup.log")
    monkeypatch.setattr(start.shutil, "which", lambda name: name)
    monkeypatch.setattr(start.socket, "socket", MagicMock())
    monkeypatch.setattr(
        start.socket, "create_connection", Mock(side_effect=TimeoutError("timed out"))
    )
    monkeypatch.setattr(start, "run", Mock())
    monkeypatch.setattr(start.subprocess, "call", Mock(return_value=0))
    processes = []

    def spawn(*args, **kwargs):
        child = Mock()
        child.poll.return_value = None
        processes.append(child)
        return child

    monkeypatch.setattr(start.subprocess, "Popen", spawn)
    monkeypatch.setattr(start.webbrowser, "open", Mock(side_effect=KeyboardInterrupt))
    monkeypatch.setattr(start.http, "open", Mock())
    return processes


def response(data):
    body = BytesIO(data)
    body.status = 200
    return body


def test_open_only_after_frontend_database_and_proxy_respond(launcher):
    start.http.open.side_effect = [
        response(b'{"ready":true}'),
        response(b'<title>OpsDesk</title><div id="root">'),
        response(
            b'import {createRoot} from "/node_modules/.vite/deps/react-dom_client.js"'
        ),
        HTTPError(
            "url",
            401,
            "Unauthorized",
            {},
            BytesIO(b'{"error":{"code":"UNAUTHORIZED"}}'),
        ),
    ]
    with pytest.raises(KeyboardInterrupt):
        start.main()
    start.socket.create_connection.assert_not_called()
    probe = start.socket.socket.return_value.__enter__.return_value
    assert probe.bind.call_args_list == [
        call(("127.0.0.1", 5000)),
        call(("127.0.0.1", 5173)),
    ]
    assert start.socket.socket.return_value.__exit__.call_count == 2
    start.webbrowser.open.assert_called_once_with(start.SITE)
    assert len(launcher) == 2 and all(p.terminate.called for p in launcher)


def test_exit_does_not_open_a_dead_site(launcher):
    def crashed(*args, **kwargs):
        launcher[0].poll.return_value = 1
        raise ConnectionRefusedError()

    start.http.open.side_effect = crashed
    with pytest.raises(RuntimeError, match="Flask exited"):
        start.main()
    start.webbrowser.open.assert_not_called()


@pytest.mark.parametrize("port,service", [(5000, "Flask"), (5173, "Vite")])
def test_bind_failure_identifies_service_and_port(launcher, port, service):
    probe = start.socket.socket.return_value.__enter__.return_value
    probe.bind.side_effect = OSError("address in use")
    with pytest.raises(RuntimeError, match=f"{service} cannot bind 127.0.0.1:{port}"):
        start.check_bind(service, port)
    assert f"{service} bind on 127.0.0.1:{port}" in start.LOG.read_text()
    assert not launcher

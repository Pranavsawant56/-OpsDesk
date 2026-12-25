from unittest.mock import Mock, call

import manage_local as manager
import pytest


@pytest.fixture
def services(monkeypatch, tmp_path):
    monkeypatch.setattr(manager, "STATE", tmp_path)
    monkeypatch.setattr(manager, "managed", Mock(return_value=False))
    monkeypatch.setattr(manager.subprocess, "Popen", Mock())
    monkeypatch.setattr(manager.subprocess, "CREATE_NO_WINDOW", 0, raising=False)
    monkeypatch.setattr(manager, "BACK", tmp_path)
    (tmp_path / ".env").touch()
    replies = {
        manager.URL["backend"] + "/health/live": (200, b'{"live":true}'),
        manager.URL["backend"] + "/health/ready": (200, b'{"ready":true}'),
        manager.URL["frontend"] + "/": (200, b"OpsDesk /src/main.tsx"),
        manager.URL["frontend"] + "/src/main.tsx": (200, b"createRoot"),
    }
    for base in manager.URL.values():
        replies[base + "/api/auth/me"] = (401, b'{"error":{"code":"UNAUTHORIZED"}}')
    monkeypatch.setattr(manager, "request", Mock(side_effect=replies.__getitem__))
    return replies


def test_reuse_and_status(services):
    assert manager.main("start") == 0
    assert manager.main("status") == 0
    manager.subprocess.Popen.assert_not_called()
    assert (
        call(manager.URL["frontend"] + "/api/auth/me") in manager.request.call_args_list
    )


def test_restart_leaves_external_services_alone(services):
    assert manager.main("restart") == 0
    assert not list(manager.STATE.glob("*.stop"))
    manager.subprocess.Popen.assert_not_called()


def test_only_start_missing_backend(services):
    def request(url):
        if url.endswith("/health/live") and not manager.subprocess.Popen.called:
            raise ConnectionRefusedError()
        return services[url]

    manager.request.side_effect = request
    assert manager.main("start") == 0
    manager.subprocess.Popen.assert_called_once()
    assert manager.subprocess.Popen.call_args.args[0][-2:] == ["_worker", "backend"]


def test_stop_only_signals_owned_worker(services):
    manager.managed.side_effect = [False, True, False]
    assert manager.main("stop") == 0
    assert manager.signal_path("backend").exists()
    assert not manager.signal_path("frontend").exists()
    manager.subprocess.Popen.assert_not_called()


@pytest.mark.parametrize(
    "url", ["backend/health/ready", "frontend/", "frontend/api/auth/me"]
)
def test_failed_health_or_proxy_does_not_launch_duplicate(services, url):
    service, path = url.split("/", 1)
    services[manager.URL[service] + "/" + path] = (503, b"{}")
    with pytest.raises(RuntimeError):
        manager.main("start")
    manager.subprocess.Popen.assert_not_called()

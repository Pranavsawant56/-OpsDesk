"""Exercise the setup guardrails without touching a database."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
import setup_local as setup


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setattr(setup, "PRIVATE", tmp_path / ".env.accounts")
    monkeypatch.setattr(setup, "RUNTIME", tmp_path / ".env")
    connection = MagicMock()
    cursor = (
        connection.__enter__.return_value.cursor.return_value.__enter__.return_value
    )
    cursor.fetchone.side_effect = [("opsdesk", "MariaDB"), None]
    cursor.fetchall.side_effect = [[], []]
    monkeypatch.setattr(setup, "connect", lambda *args: connection)
    return cursor


url = SimpleNamespace(username="root", password="")


@pytest.mark.parametrize("collision", ["table", "account", "test_schema"])
def test_refuse_existing(local, collision):
    if collision == "test_schema":
        local.fetchone.side_effect = [("opsdesk", "MariaDB"), ("opsdesk_test",)]
    else:
        local.fetchall.side_effect = (
            [[("tickets",)]] if collision == "table" else [[], [("opsdesk_app",)]]
        )
    with pytest.raises(SystemExit):
        setup.provision(url)
    assert not setup.PRIVATE.exists() and not setup.RUNTIME.exists()
    assert all(
        c.args[0].startswith(("SELECT", "SHOW")) for c in local.execute.call_args_list
    )


def test_separate_credentials(local):
    setup.provision(url)

    def read(path):
        return dict(line.split("=", 1) for line in path.read_text().splitlines())

    app = read(setup.RUNTIME)
    private = read(setup.PRIVATE)
    assert app["DB_USER"] == "opsdesk_app"
    assert app["DB_PASSWORD"] == private["opsdesk_app"]
    assert len(set(private.values())) == 3
    assert set(app.values()).isdisjoint(
        [private["opsdesk_test"], private["opsdesk_migrate"], "root"]
    )
    statements = [c.args[0] for c in local.execute.call_args_list]
    assert sum(s.startswith("CREATE USER") for s in statements) == 3
    assert not any(s.startswith(("DROP", "ALTER", "DELETE")) for s in statements)

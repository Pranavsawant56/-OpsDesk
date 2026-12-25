"""Check an existing test ticket and its attachment from a fresh Python process."""

import json
import sys
from pathlib import Path


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from app import create_app
    from app.models import db

    expected = json.load(sys.stdin)
    directory, path, url = sys.argv[1:]
    app = create_app(testing=True)
    app.config["UPLOAD_DIRECTORY"] = Path(directory)
    with app.app_context():
        if (
            db.engine.url.database != "opsdesk_test"
            or db.engine.url.username != "opsdesk_test"
        ):
            raise RuntimeError("Invalid test database")
    c = app.test_client()
    response = c.post(
        "/api/auth/login",
        json={"email": "employee@example.test", "password": expected["password"]},
        headers={"X-OpsDesk": "1"},
    )
    if response.status_code != 200:
        raise RuntimeError("Fresh process login failed")
    ticket = c.get("/api" + path)
    attachment = c.get("/api" + url)
    if (
        ticket.status_code != 200
        or ticket.json["data"]["ticket_number"] != expected["number"]
    ):
        raise RuntimeError("Ticket persistence check failed")
    if attachment.status_code != 200 or attachment.data.hex() != expected["file"]:
        raise RuntimeError("Attachment persistence check failed")


if __name__ == "__main__":
    main()

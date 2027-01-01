"""The script that looks at the API and the site after a release, against a local server."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from scripts.check_release import main

SALON = {"slug": "rose", "name": "Rose & Co"}


@pytest.fixture()
def server():
    """Plays both the API and the site. Tests change `answers` to break something."""
    page = (200, "<html>Welcome</html>")
    answers = {
        "/api/health/ready": (200, json.dumps({"status": "ready", "commit": "abc1234"})),
        "/api/salons": (200, json.dumps([SALON])),
        "/site/": page,
        "/site/search": page,
        "/site/salons/rose": (200, "<html><h1>Rose &amp; Co</h1></html>"),
        "/site/admin/login": page,
        "/site/platform/login": page,
    }
    asked = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.path)
            status, body = answers.get(self.path, (404, "nothing here"))
            self.send_response(status)
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *args):
            pass

    http = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    http.answers, http.asked = answers, asked
    http.addresses = [f"http://127.0.0.1:{http.server_port}/api", f"http://127.0.0.1:{http.server_port}/site/"]
    yield http
    http.shutdown()
    http.server_close()


def test_passes_and_shows_the_commit_when_all_is_well(server, capsys):
    main(server.addresses)

    assert "abc1234" in capsys.readouterr().out
    assert set(server.asked) == set(server.answers)


@pytest.mark.parametrize(
    "path, answer",
    [
        ("/api/health/ready", (503, json.dumps({"status": "database did not answer", "commit": "abc1234"}))),
        ("/api/health/ready", (200, "<html>Sign in to Vercel</html>")),
        ("/api/health/ready", (200, "[]")),
        ("/api/salons", (500, "{}")),
        ("/site/search", (500, "")),
        ("/site/salons/rose", (200, "<html>Something went wrong</html>")),
    ],
)
def test_fails_and_still_checks_the_rest(server, capsys, path, answer):
    server.answers[path] = answer

    with pytest.raises(SystemExit) as stopped:
        main(server.addresses)

    assert stopped.value.code == 1
    assert capsys.readouterr().out.count("FAILED") == 1
    assert "/site/platform/login" in server.asked


def test_fails_when_nothing_answers(server, capsys):
    server.shutdown()
    server.server_close()

    with pytest.raises(SystemExit) as stopped:
        main(server.addresses)

    assert stopped.value.code == 1
    assert "FAILED" in capsys.readouterr().out


def test_no_salons_is_not_a_failure(server, capsys):
    """The demo salons are removed before the first real one joins."""
    server.answers["/api/salons"] = (200, "[]")

    main(server.addresses)

    assert "no salons" in capsys.readouterr().out

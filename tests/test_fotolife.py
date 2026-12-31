"""本文に書く画像 URL の選び方を、手元の HTTP サーバに問い合わせて確かめる。フォトライフには接続しない。"""

from __future__ import annotations

import contextlib
import io
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import fotolife  # noqa: E402


class PreferOriginalTest(unittest.TestCase):
    def setUp(self) -> None:
        self.requested: list[tuple[str, str]] = []
        test = self

        class Handler(BaseHTTPRequestHandler):
            def do_HEAD(self) -> None:
                test.requested.append((self.command, self.path))
                self.send_response(test.status)
                self.end_headers()

            def log_message(self, *args: object) -> None:
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}/images/20261231.png"
        self.original_url = f"http://127.0.0.1:{self.server.server_port}/images/20261231_original.png"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def prefer_original(self, status: int) -> tuple[str, str]:
        self.status = status
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            return fotolife.prefer_original(self.url), stderr.getvalue()

    def test_uses_original_when_it_exists(self) -> None:
        self.assertEqual(self.prefer_original(200), (self.original_url, ""))
        self.assertEqual(self.requested, [("HEAD", "/images/20261231_original.png")])

    def test_uses_returned_url_when_original_does_not_exist(self) -> None:
        for status in (403, 404):
            with self.subTest(status=status):
                self.assertEqual(self.prefer_original(status), (self.url, ""))

    def test_warns_and_uses_returned_url_when_check_fails(self) -> None:
        url, stderr = self.prefer_original(503)
        self.assertEqual(url, self.url)
        self.assertIn("HTTP 503", stderr)


if __name__ == "__main__":
    unittest.main()

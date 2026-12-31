"""はてなブログへ送る直前の点検を、CLI の終了コードと書き換え後のファイルで確かめる。"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

CLI = Path(__file__).resolve().parent.parent / "scripts" / "prepare_push.py"
JST = timezone(timedelta(hours=9))


def text(date: str, extra: str = "") -> str:
    return f"---\nTitle: テスト\nDate: {date}\n{extra}---\n\n本文\nDate: 本文の行\n"


class PreparePushTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name) / "20270101"
        self.dir.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def entry(self, name: str, content: str) -> Path:
        path = self.dir / f"{name}.md"
        path.write_text(content, encoding="utf-8")
        return path

    def run_cli(self, *entries: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(CLI), *map(str, entries)], capture_output=True, text=True)

    def test_future_entry_becomes_scheduled_draft_and_past_entry_is_unchanged(self) -> None:
        future_date = (datetime.now(JST) + timedelta(hours=1)).isoformat(timespec="seconds")
        past_date = (datetime.now(JST) - timedelta(hours=1)).isoformat(timespec="seconds")
        future, past = self.entry("1", text(future_date)), self.entry("2", text(past_date))

        result = self.run_cli(future, past)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(future.read_text(encoding="utf-8"), text(future_date, "Draft: true\nScheduled: true\n"))
        self.assertEqual(past.read_text(encoding="utf-8"), text(past_date))

    def test_already_scheduled_entry_is_unchanged_until_its_date_and_then_loses_the_flags(self) -> None:
        flags = "Draft: true\nScheduled: true\n"
        future_date = (datetime.now(JST) + timedelta(hours=1)).isoformat(timespec="seconds")
        past_date = (datetime.now(JST) - timedelta(hours=1)).isoformat(timespec="seconds")
        future, past = self.entry("1", text(future_date, flags)), self.entry("2", text(past_date, flags))

        result = self.run_cli(future, past)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(future.read_text(encoding="utf-8"), text(future_date, flags))
        self.assertEqual(past.read_text(encoding="utf-8"), text(past_date))

    def test_date_without_timezone_is_read_as_jst(self) -> None:
        # 日本時間では1時間前。UTC とみなすと未来になる。
        past = self.entry("1", text((datetime.now(JST) - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%S")))
        before = past.read_text(encoding="utf-8")

        self.assertEqual(self.run_cli(past).returncode, 0)
        self.assertEqual(past.read_text(encoding="utf-8"), before)

    def test_stops_without_writing_when_url_differs_from_location(self) -> None:
        future_date = (datetime.now(JST) + timedelta(hours=1)).isoformat(timespec="seconds")
        future = self.entry("1", text(future_date))
        moved = self.entry("2", text("2020-01-01T00:00:00+09:00", "URL: https://example.com/entry/20200101/2\n"))

        result = self.run_cli(future, moved)

        self.assertEqual(result.returncode, 1)
        self.assertIn("20200101/2", result.stderr)
        self.assertEqual(future.read_text(encoding="utf-8"), text(future_date))

    def test_accepts_entry_whose_url_matches_location(self) -> None:
        entry = self.entry("3", text("2020-01-01T00:00:00+09:00", "URL: https://example.com/entry/20270101/3\n"))
        self.assertEqual(self.run_cli(entry).returncode, 0)


if __name__ == "__main__":
    unittest.main()

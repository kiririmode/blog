#!/usr/bin/env python3
"""blogsync push の直前に、公開済みエントリを点検し、公開日時が未来なら予約投稿の形にする。

GitHub Actions の公開ジョブと `npm run publish` が、送る直前に動かす。

- `Date` が未来: front matter に `Draft: true` と `Scheduled: true` を足す。はてなブログは、この2つが揃った
  エントリを `Date` の時刻に公開する。足さずに送ると、その場で公開される恐れがある。
- `Date` を過ぎたのに `Scheduled` が残っている: `Draft` と `Scheduled` を外す。
- `URL` とファイルの場所が食い違う: 何も書き換えずに止まる。blogsync 0.21 以降は、公開済みエントリの URL を
  ファイルの場所に合わせて変えるためである。

Usage:
    python3 scripts/prepare_push.py <公開済みエントリ>...
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

import front_matter


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("entries", type=Path, nargs="+", help="公開済みエントリの Markdown")
    args = parser.parse_args()

    now = datetime.now(front_matter.JST)
    changed: dict[Path, str] = {}
    errors = []
    for entry in args.entries:
        try:
            content = entry.read_text(encoding="utf-8")
            front_matter.ensure_url_matches(content, entry)
            if (new_content := front_matter.schedule(content, now)) != content:
                changed[entry] = new_content
        except (OSError, ValueError) as e:
            errors.append(f"{entry}: {e}")
    if errors:
        print("\n".join(f"Error: {e}" for e in errors), file=sys.stderr)
        sys.exit(1)

    for entry, content in changed.items():
        entry.write_text(content, encoding="utf-8")
        print(f"予約の指定を直しました: {entry}")


if __name__ == "__main__":
    main()

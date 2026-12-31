"""公開準備と、はてなブログへ送る直前の、front matter の更新と点検。

書き換えるのは `Draft`、`Scheduled`、`Date` の行だけである。他の行は、並び順も書式も変えない。
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

JST = timezone(timedelta(hours=9))

_FRONT_MATTER = re.compile(r"\A---\n(?P<body>.*?\n)---\n", re.DOTALL)
_DATE_LINE = re.compile(r"^Date:[ \t]*(?P<value>.*)$", re.MULTILINE)
_DRAFT_LINE = re.compile(r"^Draft:.*\n", re.MULTILINE)
_SCHEDULED_LINE = re.compile(r"^Scheduled:.*\n", re.MULTILINE)
_URL_LINE = re.compile(r"^URL:[ \t]*https?://[^/]+/entry/(?P<path>\S+)[ \t]*$", re.MULTILINE)


class MissingDateError(ValueError):
    """Date を保とうとしたが、front matter に Date がない。"""


def publish(content: str, now: datetime | None) -> tuple[str, datetime]:
    """下書きの content を公開済みエントリの形にし、その Date とともに返す。

    `Draft` の行を消す。now を渡したときは `Date` を now にし、None のときは `Date` を保つ。
    保った `Date` にタイムゾーンがなければ、ブログのタイムゾーンである日本時間とみなす。
    """
    match = _FRONT_MATTER.match(content)
    if not match:
        raise ValueError("front matter が見つかりません（先頭が --- で始まっていません）")
    front_matter = _DRAFT_LINE.sub("", match.group("body"))

    if now is None:
        date_match = _DATE_LINE.search(front_matter)
        if not date_match:
            raise MissingDateError("front matter に Date がありません")
        date = _parse_date(date_match.group("value"))
    else:
        date = now.astimezone(JST).replace(microsecond=0)
        date_line = f"Date: {date.isoformat()}"
        if _DATE_LINE.search(front_matter):
            front_matter = _DATE_LINE.sub(lambda _: date_line, front_matter, count=1)
        else:
            front_matter += date_line + "\n"

    return f"---\n{front_matter}---\n" + content[match.end():], date


def schedule(content: str, now: datetime) -> str:
    """`Date` が now より後なら、`Draft: true` と `Scheduled: true` を付けた content を返す。

    now 以前なら、残っている予約の指定を外す。付けたまま送ると、公開済みのエントリが下書きに戻るためである。
    """
    match = _FRONT_MATTER.match(content)
    if not match:
        raise ValueError("front matter が見つかりません（先頭が --- で始まっていません）")
    front_matter = match.group("body")
    date_match = _DATE_LINE.search(front_matter)
    is_future = date_match is not None and _parse_date(date_match.group("value")) > now
    if not is_future and not _SCHEDULED_LINE.search(front_matter):
        return content
    front_matter = _SCHEDULED_LINE.sub("", _DRAFT_LINE.sub("", front_matter))
    if is_future:
        front_matter += "Draft: true\nScheduled: true\n"
    return f"---\n{front_matter}---\n" + content[match.end():]


def ensure_url_matches(content: str, entry: Path) -> None:
    """front matter の `URL` があるとき、それがファイルの場所と同じエントリを指すことを確かめる。"""
    match = _FRONT_MATTER.match(content)
    url_match = _URL_LINE.search(match.group("body")) if match else None
    located = f"{entry.parent.name}/{entry.stem}"
    if url_match and url_match.group("path") != located:
        raise ValueError(f"URL（{url_match.group('path')}）とファイルの場所（{located}）が違います。このまま送ると公開済みの URL が変わります")


def _parse_date(value: str) -> datetime:
    """`Date` の値を読む。タイムゾーンがなければ、ブログのタイムゾーンである日本時間とみなす。"""
    try:
        date = datetime.fromisoformat(value.strip())
    except ValueError as e:
        raise ValueError(f"Date の形式が読めません: {value}") from e
    return date if date.tzinfo else date.replace(tzinfo=JST)

"""はてなフォトライフへの画像のアップロード。

本文には、元の大きさの画像の URL（`_original` 版）があればそれを、なければ API が返す画像 URL を書く（docs/adr/0005）。
認証には環境変数 HATENA_USERNAME と HATENA_API_KEY を使う。
"""

from __future__ import annotations

import base64
import hashlib
import os
import secrets
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

FOTOLIFE_POST_URL = "https://f.hatena.ne.jp/atom/post"
HATENA_NS = "http://www.hatena.ne.jp/info/xmlns#"
TIMEOUT_SECONDS = 10


def upload_png(png: Path, title: str) -> str:
    """PNG をフォトライフにアップロードし、本文に書く画像 URL を返す。"""
    username = os.environ.get("HATENA_USERNAME")
    api_key = os.environ.get("HATENA_API_KEY")
    if not username or not api_key:
        raise RuntimeError("HATENA_USERNAME and HATENA_API_KEY environment variables are required")

    body = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<entry xmlns="http://purl.org/atom/ns#">'
        f"<title>{escape(title)}</title>"
        f'<content mode="base64" type="image/png">{base64.b64encode(png.read_bytes()).decode()}</content>'
        "</entry>"
    ).encode()
    request = urllib.request.Request(
        FOTOLIFE_POST_URL,
        data=body,
        method="POST",
        headers={
            "Authorization": 'WSSE profile="UsernameToken"',
            "X-WSSE": _wsse_header(username, api_key),
            "Content-Type": "application/xml",
        },
    )
    try:
        with urllib.request.urlopen(request) as response:
            xml = response.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"フォトライフへのアップロードに失敗しました: HTTP {e.code} {e.read().decode(errors='replace')}") from e

    image_url = ET.fromstring(xml).findtext(f"{{{HATENA_NS}}}imageurl")
    if not image_url:
        raise RuntimeError(f"フォトライフの応答に画像 URL がありません: {xml.decode(errors='replace')}")
    return prefer_original(image_url)


def prefer_original(image_url: str) -> str:
    """元の大きさの画像があればその URL を、なければ image_url を返す。

    フォトライフは、表示の横幅より広い画像を縮小し、元の画像を `_original` 付きの名前で置く。
    縮小しなかった画像には `_original` 版がなく、403 が返る。
    """
    stem, dot, extension = image_url.rpartition(".")
    original_url = f"{stem}_original{dot}{extension}"
    try:
        with urllib.request.urlopen(urllib.request.Request(original_url, method="HEAD"), timeout=TIMEOUT_SECONDS):
            return original_url
    except urllib.error.HTTPError as e:
        e.close()
        if e.code in (403, 404):
            return image_url
        reason = f"HTTP {e.code}"
    except OSError as e:
        reason = str(e)
    # アップロードは済んでいるので、止めずに、上げた画像の URL を失わないようにする。
    print(f"  warning: {original_url} の有無を確かめられません（{reason}）。{image_url} を使います", file=sys.stderr)
    return image_url


def _wsse_header(username: str, api_key: str) -> str:
    nonce = secrets.token_bytes(20)
    created = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    digest = hashlib.sha1(nonce + created.encode() + api_key.encode()).digest()
    return (
        f'UsernameToken Username="{username}", '
        f'PasswordDigest="{base64.b64encode(digest).decode()}", '
        f'Nonce="{base64.b64encode(nonce).decode()}", '
        f'Created="{created}"'
    )

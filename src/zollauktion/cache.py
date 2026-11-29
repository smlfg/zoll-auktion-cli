from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from .config import ensure_private_dir

TTL_SECONDS = 300


class Cache:
    def __init__(self, directory: Path, ttl: int = TTL_SECONDS):
        self.directory = directory
        self.ttl = ttl
        self._ready = False

    def _prepare(self) -> bool:
        if self._ready:
            return True
        try:
            ensure_private_dir(self.directory)
        except OSError:
            return False
        self._ready = True
        return True

    def _path(self, url: str) -> Path:
        digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
        return self.directory / f"{digest}.json"

    def get(self, url: str):
        if not self._prepare():
            return None
        path = self._path(url)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        timestamp = data.get("ts")
        if not isinstance(timestamp, (int, float)):
            return None
        if time.time() - timestamp > self.ttl:
            return None
        status = data.get("status")
        text = data.get("text")
        if not isinstance(status, int) or not isinstance(text, str):
            return None
        from .client import Response

        return Response(
            status=status,
            content_type=str(data.get("content_type", "")),
            text=text,
            url=str(data.get("url", url)),
        )

    def put(self, url: str, response) -> None:
        if not self._prepare():
            return
        path = self._path(url)
        data = {
            "ts": time.time(),
            "status": response.status,
            "content_type": response.content_type,
            "text": response.text,
            "url": response.url,
        }
        try:
            path.write_text(
                json.dumps(data, ensure_ascii=False),
                encoding="utf-8",
            )
            path.chmod(0o600)
        except OSError:
            pass

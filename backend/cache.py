"""Content-addressed disk cache for translations and synthesized speech.

Retrying a dub, or dubbing a video someone already watched, reuses the work done before
instead of calling the paid/throttled services again. Entries older than `cache_days` are
pruned when the server starts.
"""

import hashlib
import json
import os
import time
from pathlib import Path

from config import settings


def key(*parts: object) -> str:
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def path(kind: str, digest: str, suffix: str) -> Path:
    folder = settings.storage_dir / "cache" / kind / digest[:2]
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{digest}{suffix}"


def write_atomic(target: Path, data: bytes) -> None:
    temporary = target.with_suffix(target.suffix + f".{os.getpid()}.tmp")
    temporary.write_bytes(data)
    os.replace(temporary, target)


def read_json(kind: str, digest: str):
    target = path(kind, digest, ".json")
    try:
        return json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def write_json(kind: str, digest: str, value: object) -> None:
    write_atomic(path(kind, digest, ".json"), json.dumps(value, ensure_ascii=False).encode("utf-8"))


def prune() -> None:
    root = settings.storage_dir / "cache"
    if not root.exists():
        return
    cutoff = time.time() - settings.cache_days * 86400
    for item in root.rglob("*"):
        try:
            if item.is_file() and item.stat().st_mtime < cutoff:
                item.unlink()
        except OSError:
            pass

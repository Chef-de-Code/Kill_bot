"""Reliable JSON persistence helpers for the Saradomin Discord bot.

Writes are performed atomically: JSON is first written to a temporary file in
exactly the same directory, flushed to disk, and then swapped into place with
os.replace(). This prevents a crash or power loss from leaving a half-written
JSON file behind.
"""

from __future__ import annotations

import copy
import json
import os
import tempfile
from pathlib import Path
from typing import Any, TypeVar

T = TypeVar("T")


def safe_load_json(path: str | Path, default: T) -> Any | T:
    """Load JSON from *path*.

    Missing or empty files return a deep copy of *default*, preventing callers
    from accidentally sharing and mutating the same default dictionary/list.
    Malformed JSON and other read errors are deliberately raised so the bot's
    existing load functions can log the problem and apply their own fallback.
    """
    target = Path(path)
    if not target.exists() or target.stat().st_size == 0:
        return copy.deepcopy(default)

    with target.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def atomic_write_json(path: str | Path, data: Any, *, indent: int = 2) -> None:
    """Write *data* as JSON without exposing a partially written destination.

    The parent directory is created automatically. The temporary file is kept
    in the destination directory so os.replace() remains an atomic filesystem
    operation on Windows as well as Linux.
    """
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)

    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=target.parent,
            prefix=f".{target.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temp_path = Path(handle.name)
            json.dump(data, handle, indent=indent, ensure_ascii=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(temp_path, target)
        temp_path = None
    finally:
        if temp_path is not None:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass

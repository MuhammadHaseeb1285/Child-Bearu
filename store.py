"""Records live in JSON files instead of a database: one file per record type.

data/sample/ holds the starter records that ship with the project. On first run they
are copied to data/live/, which is where every change is written.
"""
import json
import os
import shutil
import threading
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
SAMPLE = BASE / "data" / "sample"
LIVE = Path(os.environ.get("CHILD_BEARU_DATA") or BASE / "data" / "live")
PHOTOS = LIVE / "photos"
BACKUPS = LIVE / "backups"

lock = threading.RLock()


def setup():
    first = not LIVE.exists()
    PHOTOS.mkdir(parents=True, exist_ok=True)
    BACKUPS.mkdir(exist_ok=True)
    if first:
        for path in SAMPLE.glob("*.json"):
            shutil.copy(path, LIVE / path.name)


def load(kind):
    path = LIVE / f"{kind}.json"
    with lock:
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def save(kind, rows):
    """Write through a temporary file so a crash cannot leave half a file behind."""
    path = LIVE / f"{kind}.json"
    with lock:
        if path.exists():
            shutil.copy(path, BACKUPS / f"{kind}.previous.json")
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(temp, path)


def get(kind, record_id):
    return next((row for row in load(kind) if row["id"] == record_id), None)


def add(kind, values):
    with lock:
        rows = load(kind)
        record = {"id": max((r["id"] for r in rows), default=0) + 1, **values,
                  "created_at": datetime.now().isoformat(timespec="seconds")}
        save(kind, rows + [record])
    return record


def update(kind, record_id, values):
    with lock:
        rows = load(kind)
        for row in rows:
            if row["id"] == record_id:
                row.update(values)
        save(kind, rows)


def delete(kind, record_id):
    with lock:
        save(kind, [r for r in load(kind) if r["id"] != record_id])

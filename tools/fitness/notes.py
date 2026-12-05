from __future__ import annotations

from datetime import datetime
from pathlib import Path

from pydantic import BaseModel


class Note(BaseModel):
    at: datetime
    text: str


def append_note(path: Path, note: Note) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(note.model_dump_json() + "\n")


def load_notes(path: Path) -> list[Note]:
    if not path.exists():
        return []
    return [Note.model_validate_json(line) for line in path.read_text().splitlines() if line.strip()]

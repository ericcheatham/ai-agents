from datetime import datetime

from tools.fitness.notes import Note, append_note, load_notes
from tools.fitness.timeline import build_timeline


def test_notes_roundtrip_in_order(tmp_path):
    path = tmp_path / "notes.jsonl"
    assert load_notes(path) == []
    append_note(path, Note(at=datetime(2026, 12, 5, 16, 13), text="Ran. Went out last night."))
    append_note(path, Note(at=datetime(2026, 12, 6, 8, 0), text="Legs sore"))
    assert [n.text for n in load_notes(path)] == ["Ran. Went out last night.", "Legs sore"]


def test_timeline_rows_carry_that_days_notes():
    store = {"days": {}, "activities": {}}
    notes = [Note(at=datetime(2026, 12, 5, 16, 13), text="Felt okay")]
    rows = build_timeline(store, [], "2026-12-04", "2026-12-05", notes)
    assert rows[0]["notes"] == []
    assert rows[1]["notes"] == ["16:13 Felt okay"]

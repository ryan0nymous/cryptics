"""
Clue store: read/write/query interface for all device JSONL files.
All mutations go through here so duplicates and ID conflicts are caught at write time.
"""

import json
import os
from pathlib import Path
from typing import Optional

DEVICES = ["anagram", "hidden", "charade", "homophone", "double_def", "reversal", "deletion"]
_CLUES_DIR = Path(__file__).parent / "clues"
_SAMPLE_DIR = Path(__file__).parent / "sample_clues"
# The real clue bank (data/clues/*.jsonl) is private and not in this repo.
# Without it, the pipeline runs on a small set of made-up sample clues.
# Set CRYPTICS_CLUES_DIR to point at any other folder of {device}.jsonl files.
if os.environ.get("CRYPTICS_CLUES_DIR"):
    DATA_DIR = Path(os.environ["CRYPTICS_CLUES_DIR"])
elif any(_CLUES_DIR.glob("*.jsonl")):
    DATA_DIR = _CLUES_DIR
else:
    DATA_DIR = _SAMPLE_DIR


def _path(device: str) -> Path:
    assert device in DEVICES, f"Unknown device: {device}"
    return DATA_DIR / f"{device}.jsonl"


def _device_from_id(clue_id: str) -> str:
    """Derives the device from a clue ID. Naively splitting on the first
    underscore breaks for double_def (splits to "double", not
    "double_def"), so check against the actual device names instead."""
    for d in DEVICES:
        if clue_id.startswith(d + "_"):
            return d
    raise ValueError(f"Cannot determine device from clue ID: {clue_id}")


def load(device: str) -> list[dict]:
    """Load all clues for a device."""
    p = _path(device)
    if not p.exists() or p.stat().st_size == 0:
        return []
    with open(p) as f:
        return [json.loads(line) for line in f if line.strip()]


def load_all() -> list[dict]:
    """Load every clue across all devices."""
    out = []
    for device in DEVICES:
        out.extend(load(device))
    return out


def save(device: str, clues: list[dict]) -> None:
    """Overwrite the store for a device. Validates before writing."""
    for c in clues:
        _validate_schema(c)
    _check_no_duplicates(clues)
    with open(_path(device), "w") as f:
        for c in clues:
            f.write(json.dumps(c) + "\n")


def append(clue: dict) -> dict:
    """
    Add a single clue to the appropriate device store.
    Assigns the next sequential ID.
    Raises ValueError on any validation failure or duplicate.
    Returns the clue with its assigned ID.
    """
    device = clue["device"]
    existing = load(device)

    # Assign ID
    next_seq = len(existing) + 1
    clue = {**clue, "id": f"{device}_{next_seq:03d}"}

    # Schema check
    _validate_schema(clue)

    # Duplicate answer check (within device)
    existing_answers = {c["answer"].upper() for c in existing}
    if clue["answer"].upper() in existing_answers:
        raise ValueError(f"Duplicate answer '{clue['answer']}' already in {device}")

    # Duplicate surface check (across all devices)
    all_surfaces = {c["surface"].lower() for c in load_all()}
    if clue["surface"].lower() in all_surfaces:
        raise ValueError(f"Duplicate surface text already exists")

    existing.append(clue)
    save(device, existing)
    return clue


def update(clue_id: str, **fields) -> dict:
    """
    Update one or more fields of an existing clue by ID (e.g. surface,
    fodder, indicator, definition, answer, status, notes).
    Re-validates the merged clue and re-checks the same duplicate
    guarantees as append(): unique answer within the device, unique
    surface text across the whole corpus.
    Raises KeyError if the ID doesn't exist, ValueError on any
    validation or duplicate failure. Returns the updated clue.
    """
    device = _device_from_id(clue_id)
    clues = load(device)
    idx = next((i for i, c in enumerate(clues) if c["id"] == clue_id), None)
    if idx is None:
        raise KeyError(f"Clue ID not found: {clue_id}")

    updated = {**clues[idx], **fields}
    if "answer" in fields:
        updated["length"] = len(updated["answer"])
    _validate_schema(updated)

    other_answers = {c["answer"].upper() for i, c in enumerate(clues) if i != idx}
    if updated["answer"].upper() in other_answers:
        raise ValueError(f"Duplicate answer '{updated['answer']}' already in {device}")

    other_surfaces = {
        c["surface"].lower()
        for d in DEVICES
        for c in load(d)
        if not (d == device and c["id"] == clue_id)
    }
    if updated["surface"].lower() in other_surfaces:
        raise ValueError("Duplicate surface text already exists")

    clues[idx] = updated
    save(device, clues)
    return updated


def update_status(clue_id: str, status: str, notes: str = "") -> None:
    """Set the status of an existing clue by ID."""
    assert status in ("draft", "approved", "rejected")
    device = _device_from_id(clue_id)
    clues = load(device)
    for c in clues:
        if c["id"] == clue_id:
            c["status"] = status
            c["notes"] = notes
            save(device, clues)
            return
    raise KeyError(f"Clue ID not found: {clue_id}")


def get_by_id(clue_id: str) -> Optional[dict]:
    device = _device_from_id(clue_id)
    for c in load(device):
        if c["id"] == clue_id:
            return c
    return None


def approved(device: Optional[str] = None, include_reserved: bool = False) -> list[dict]:
    """
    Return all approved clues, optionally filtered by device.
    By default excludes clues flagged with reserved=True (e.g. used as a
    worked example in the book's front matter -- see mark_reserved()) so
    chapter rendering never resurfaces a clue the reader has already
    seen solved for them. Pass include_reserved=True to bypass this
    (e.g. for auditing which clues are reserved and why).
    """
    src = load(device) if device else load_all()
    clues = [c for c in src if c["status"] == "approved"]
    if not include_reserved:
        clues = [c for c in clues if not c.get("reserved")]
    return clues


def mark_reserved(clue_id: str, reason: str) -> dict:
    """
    Flags a clue as reserved (excluded from approved() by default, and
    therefore from chapter rendering) without changing its status --
    it's still a valid, approved clue, just spent on a specific
    non-chapter use (e.g. a worked example in front matter). Reversible
    via update(clue_id, reserved=False).
    """
    return update(clue_id, reserved=True, reserved_reason=reason)


def reserved_clues() -> list[dict]:
    """All clues currently flagged reserved, across every device."""
    return [c for c in load_all() if c.get("reserved")]


def set_book_selection(device: str, ordered_clue_ids: list[str]) -> None:
    """
    Records the curated, ordered subset of a device's approved clues that
    will actually appear in this book -- distinct from approved(), which
    is the full curation-eligible pool. `ordered_clue_ids` is the final
    in-chapter order; list position becomes the clue's `book_order`
    (1-indexed), which is what the checking-letter hint chip system will
    reference (e.g. "Clue 16" means book_order == 16 within that device's
    chapter, not a corpus ID).

    Replaces any prior selection for this device wholesale: every clue in
    `ordered_clue_ids` gets stamped with its position, every other clue in
    the device has `book_order` cleared to None (excluded from this book).
    Re-running with a revised list is the expected way to change curation
    or reorder -- don't hand-edit book_order values.

    Raises ValueError if a clue ID is unknown, listed twice, not
    `approved`, or flagged `reserved` (reserved clues are spent on front
    matter and must not also appear in a chapter).
    """
    from collections import Counter

    clues = load(device)
    by_id = {c["id"]: c for c in clues}

    unknown = [cid for cid in ordered_clue_ids if cid not in by_id]
    if unknown:
        raise ValueError(f"Unknown clue IDs for device {device}: {unknown}")

    dupes = [cid for cid, n in Counter(ordered_clue_ids).items() if n > 1]
    if dupes:
        raise ValueError(f"Duplicate clue IDs in selection: {dupes}")

    not_approved = [cid for cid in ordered_clue_ids if by_id[cid]["status"] != "approved"]
    if not_approved:
        raise ValueError(f"Not approved, cannot include in book: {not_approved}")

    reserved = [cid for cid in ordered_clue_ids if by_id[cid].get("reserved")]
    if reserved:
        raise ValueError(f"Reserved clues cannot be in book selection: {reserved}")

    order_map = {cid: i + 1 for i, cid in enumerate(ordered_clue_ids)}
    updated = []
    for c in clues:
        c = dict(c)
        c["book_order"] = order_map.get(c["id"])
        updated.append(c)
    save(device, updated)


def book_selection(device: Optional[str] = None) -> list[dict]:
    """
    The curated clues actually included in this book, in final book
    order. Only returns clues with a `book_order` set via
    set_book_selection() -- most approved clues will not have one, since
    this book uses a curated subset (~150 of 839), not the full corpus.
    When device is None, groups by device first, then by book_order
    within each device (book_order is chapter-local, not a single global
    sequence).
    """
    src = load(device) if device else load_all()
    clues = [c for c in src if c.get("book_order") is not None]
    clues.sort(key=lambda c: (c["device"], c["book_order"]))
    return clues


def stats() -> dict:
    """Return counts per device."""
    return {
        d: {
            "total": len(load(d)),
            "approved": len([c for c in load(d) if c["status"] == "approved"]),
            "draft": len([c for c in load(d) if c["status"] == "draft"]),
            "rejected": len([c for c in load(d) if c["status"] == "rejected"]),
        }
        for d in DEVICES
    }


# ---------------------------------------------------------------------------
# Internal validation
# ---------------------------------------------------------------------------

def _validate_schema(c: dict) -> None:
    required = {"id", "device", "answer", "length", "fodder",
                "indicator", "definition", "surface", "status"}
    missing = required - set(c.keys())
    if missing:
        raise ValueError(f"Missing fields: {missing}")
    if c["device"] not in DEVICES:
        raise ValueError(f"Unknown device: {c['device']}")
    if len(c["answer"]) != c["length"]:
        raise ValueError(f"length mismatch for {c['answer']}")
    if c["status"] not in ("draft", "approved", "rejected"):
        raise ValueError(f"Bad status: {c['status']}")
    if "\u2014" in c["surface"] or "--" in c["surface"]:
        raise ValueError(f"Em dash in surface: {c['surface']}")
    if c["answer"].lower() in c["surface"].lower():
        raise ValueError(f"Answer visible in surface: {c['answer']}")
    import re
    m = re.search(r"\((\d+)\)", c["surface"])
    if not m or int(m.group(1)) != c["length"]:
        raise ValueError(f"Enumeration missing or wrong in surface: {c['surface']}")


def _check_no_duplicates(clues: list[dict]) -> None:
    answers = [c["answer"].upper() for c in clues]
    if len(answers) != len(set(answers)):
        from collections import Counter
        dupes = [a for a, n in Counter(answers).items() if n > 1]
        raise ValueError(f"Duplicate answers: {dupes}")
    surfaces = [c["surface"].lower() for c in clues]
    if len(surfaces) != len(set(surfaces)):
        raise ValueError("Duplicate surface texts found")

"""Gap drivers: why a practice fell short (materials, time, class size...), counted for the block officer.

Claude picks a driver for each item rated partly/no when it writes the packet (services/packet.py), choosing
from the list below. The list stays small on purpose, so the block page doesn't fill up with one-off labels:
1. Claude is shown the existing drivers and must reuse one if any fits.
2. A proposed new driver whose name matches an existing one (same slug) is merged into it.
3. Once there are MAX_DRIVERS drivers, new proposals are saved as 'other'.
4. The block page only shows a driver shared by enough schools (block.MIN_SCHOOLS).
"""

import json
import re

from app import db

# Seeded drivers. Their labels are translated in frontend/src/lib/strings.js (driver.<id>).
SEEDED = [
    ("materials_missing", "Materials or books not available"),
    ("time_pressure", "Time or syllabus pressure"),
    ("large_or_multigrade", "Large or multi-grade class"),
    ("method_unclear", "Teacher unsure how to do it"),
    ("children_absent_or_language", "Children absent, new, or need home-language support"),
    ("other", "Other reasons"),
]
MAX_DRIVERS = 10


def seed_drivers():
    """Add any missing seeded driver (also on older databases)."""
    for driver_id, label in SEEDED:
        db.execute("INSERT OR IGNORE INTO drivers (id, label, seeded) VALUES (?, ?, 1)", (driver_id, label))


def known_drivers():
    """{id: label}, oldest first: the list Claude must choose from."""
    return {row["id"]: row["label"] for row in db.query("SELECT id, label FROM drivers ORDER BY created_at, rowid")}


def slug(label):
    return re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")[:40]


def resolve_driver(driver_id, new_label):
    """The driver id to save for one tag from Claude. Adds a new driver only when it is really new."""
    known = known_drivers()
    if driver_id in known and driver_id != "new":
        return driver_id
    # Claude may also invent an id instead of using "new": treat it as the proposed name.
    label = (new_label or (driver_id if driver_id != "new" else "") or "").replace("_", " ").strip()
    if not label:
        return "other"
    new_id = slug(label)
    if not new_id:
        return "other"
    if new_id in known:
        return new_id
    for known_id, known_label in known.items():  # same name, different id
        if slug(known_label) == new_id:
            return known_id
    if len(known) >= MAX_DRIVERS:
        return "other"
    db.execute("INSERT OR IGNORE INTO drivers (id, label, seeded) VALUES (?, ?, 0)", (new_id, label[:60]))
    return new_id


def save_drivers(visit_id, tags, rubric):
    """Replace a visit's drivers with Claude's tags. Only items rated partly/no keep a driver.

    tags: [{item_id, driver_id, new_driver_label, evidence}]. Safe to call again on retry.
    """
    db.execute("DELETE FROM visit_drivers WHERE visit_id = ?", (visit_id,))
    for tag in tags:
        item_id = tag.get("item_id")
        if rubric.get(item_id) not in ("partly", "no"):
            continue
        driver_id = resolve_driver(tag.get("driver_id"), tag.get("new_driver_label"))
        db.execute(
            "INSERT OR REPLACE INTO visit_drivers (visit_id, item_id, driver_id, evidence) VALUES (?, ?, ?, ?)",
            (visit_id, item_id, driver_id, (tag.get("evidence") or "")[:200]),
        )


def visit_drivers(visit_id):
    """[{item_id, driver_id, label, evidence}] for the mentor's packet page."""
    return db.query(
        "SELECT vd.item_id, vd.driver_id, d.label, vd.evidence FROM visit_drivers vd"
        " JOIN drivers d ON d.id = vd.driver_id WHERE vd.visit_id = ? ORDER BY vd.item_id",
        (visit_id,),
    )


def focus_reason(visit_id, item_id):
    """Why the item fell short at that visit, for the next visit to follow up on.

    The mentor's own answer to the "why?" question if there is one, else the driver Claude read from the notes.
    """
    if not item_id:
        return None
    visit = db.query_one("SELECT probes_json FROM visits WHERE id = ?", (visit_id,))
    for probe in json.loads((visit or {}).get("probes_json") or "[]"):
        if probe.get("item_id") == item_id and (probe.get("answer") or "").strip():
            return probe["answer"].strip()
    driver = db.query_one(
        "SELECT d.label FROM visit_drivers vd JOIN drivers d ON d.id = vd.driver_id"
        " WHERE vd.visit_id = ? AND vd.item_id = ? AND vd.driver_id != 'other'",
        (visit_id, item_id),
    )
    return driver["label"] if driver else None


def probe_lines(probes, items):
    """The answered "why?" questions as note lines (for the visit report): '<item>: <question> → <answer>'."""
    lines = []
    for probe in probes:
        if not (probe.get("answer") or "").strip():
            continue
        item = items.get(probe.get("item_id") or "")
        about = f"{item['text']['en']}: " if item else ""
        lines.append(f"Why ({about}{probe['question']}) → {probe['answer']}")
    return lines

"""Block view logic: read visits, packets and follow-ups, hand only counts to the block officer."""

import json

from app import db
from app.controllers.checklists import items_for_visit
from app.services import knowledge
from app.services.block import MIN_SCHOOLS, aggregate_drivers, aggregate_needs, compute_metrics


def block_summary():
    approved = db.query(
        "SELECT v.id, v.school_id, v.teacher_id, v.observed_at, p.approved_at, p.original_json, p.edited_json"
        " FROM visits v JOIN packets p ON p.visit_id = v.id"
        " WHERE v.status = 'approved' ORDER BY p.approved_at, v.id"
    )

    latest_need = {}
    latest_by_teacher = {}  # teacher_id -> (school_id, visit_id) of their latest approved visit
    packets = []
    for row in approved:
        packet = json.loads(row["edited_json"] or row["original_json"])
        latest_need[row["school_id"]] = packet.get("need_area")  # rows are oldest first, so the last one wins
        latest_by_teacher[row["teacher_id"]] = (row["school_id"], row["id"])
        packets.append(
            {
                "observed_at": row["observed_at"],
                "approved_at": row["approved_at"],
                "edited": bool(row["edited_json"]),
                "has_action": bool((packet.get("follow_up") or "").strip()),
            }
        )

    labels = {area_id: area["label"] for area_id, area in knowledge.need_areas().items()}
    synced = db.query_one("SELECT COUNT(*) AS n FROM visits")["n"]
    followups = db.query("SELECT status, teacher_rating FROM followups")

    return {
        "drivers": block_drivers(latest_by_teacher.values()),
        "schools_total": db.query_one("SELECT COUNT(*) AS n FROM schools")["n"],
        "min_schools": MIN_SCHOOLS,  # needs shared by fewer schools are grouped as "other"
        **aggregate_needs({k: v for k, v in latest_need.items() if v}, labels),
        "metrics": compute_metrics(synced, packets, followups),
    }


def block_drivers(latest_visits):
    """Why practices fall short, by checklist area, from each teacher's latest approved visit.

    `latest_visits`: (school_id, visit_id) pairs, one per teacher. A school's reasons are the combined reasons of
    its teachers, so approving one teacher's visit never wipes out another teacher's. Schools are still counted
    once. Each weak item's driver is placed under the item's need area in the checklist that visit used.
    Only area ids, driver ids and counts go out.
    """
    by_school = {}
    for school_id, visit_id in latest_visits:
        rows = db.query("SELECT item_id, driver_id FROM visit_drivers WHERE visit_id = ?", (visit_id,))
        if not rows:
            continue
        items = items_for_visit(db.query_one("SELECT checklist_id FROM visits WHERE id = ?", (visit_id,)))
        pairs = {(items[row["item_id"]]["need_area"], row["driver_id"]) for row in rows if row["item_id"] in items}
        if pairs:
            by_school.setdefault(school_id, set()).update(pairs)
    labels = {row["id"]: row["label"] for row in db.query("SELECT id, label FROM drivers")}
    return aggregate_drivers(by_school, labels, list(knowledge.need_areas()))

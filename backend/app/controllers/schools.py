"""School logic: read from the db, add a suggested visit focus."""

import json

from fastapi import HTTPException

from app import db
from app.controllers.checklists import items_for_visit
from app.controllers.followups import open_followups
from app.controllers.history import teacher_history
from app.services import knowledge
from app.services.focus import suggest_focus
from app.services.visit_focus import suggest_visit_focus


# The demo mentor's cluster: the first schools seeded (Wagholi, Lonikand, Kesnand). The block officer's
# counts and the state's checklist insights still use every school.
MENTOR_SCHOOLS = 3


def list_schools():
    schools = db.query(
        "SELECT * FROM (SELECT * FROM schools ORDER BY id LIMIT ?) ORDER BY name",
        (MENTOR_SCHOOLS,),
    )
    for school in schools:
        school["focus"] = suggest_focus(school)
        # For search and filters on the home screen.
        school["teacher_names"] = [
            row["name"] for row in db.query("SELECT name FROM teachers WHERE school_id = ? ORDER BY grade", (school["id"],))
        ]
        school["open_actions"] = len(open_followups(school["id"]))
        school["last_visit"] = db.query_one(
            "SELECT MAX(p.approved_at) AS last FROM visits v JOIN packets p ON p.visit_id = v.id"
            " WHERE v.school_id = ? AND v.status = 'approved'",
            (school["id"],),
        )["last"]
    return schools


def get_school(school_id):
    school = db.query_one("SELECT * FROM schools WHERE id = ?", (school_id,))
    if not school:
        raise HTTPException(status_code=404, detail="School not found")

    school["focus"] = suggest_focus(school)
    school["teachers"] = db.query(
        "SELECT * FROM teachers WHERE school_id = ? ORDER BY grade", (school_id,)
    )
    # Each teacher's coaching so far, across mentors. Part of the offline pack, so it opens in school.
    for teacher in school["teachers"]:
        teacher["history"] = teacher_history(teacher["id"])
        # "Most needed" and "not looked at recently" focus for the next visit (works offline: part of the pack).
        teacher["focus_suggestion"] = focus_suggestion(teacher["id"], school)
    # Actions agreed at the last visit, for the CRP to check this time.
    school["open_followups"] = open_followups(school_id)
    return school


def focus_suggestion(teacher_id, school):
    """Collect the teacher's synced visits and checked actions, then apply the rules in services/visit_focus.py."""
    rows = db.query(
        "SELECT v.id, v.observed_at, v.rubric_json, v.checklist_id, v.status, p.original_json, p.edited_json,"
        " f.status AS result"
        " FROM visits v LEFT JOIN packets p ON p.visit_id = v.id LEFT JOIN followups f ON f.visit_id = v.id"
        " WHERE v.teacher_id = ? AND v.status IN ('ready', 'approved') ORDER BY v.observed_at DESC, v.id DESC",
        (teacher_id,),
    )
    visits, actions, checklists = [], [], {}
    for row in rows:
        key = row["checklist_id"]
        if key not in checklists:
            checklists[key] = items_for_visit(row)
        items = checklists[key]
        rubric = json.loads(row["rubric_json"] or "{}")
        ratings = [(items[i]["need_area"], r) for i, r in rubric.items() if i in items]
        visits.append({"date": row["observed_at"] or "", "ratings": ratings})
        packet = json.loads(row["edited_json"] or row["original_json"] or "{}")
        priority = items.get(packet.get("priority_rubric_item"))
        if row["status"] == "approved" and row["result"] and priority:
            actions.append({"need_area": priority["need_area"], "result": row["result"]})
    visits = [visit for visit in visits if visit["date"]]
    return suggest_visit_focus(visits, actions, school, knowledge.visit_focuses())

"""Suggest a visit focus for one teacher, from three angles. Pure rules, no AI.

The mentor sees the suggestions side by side and picks one, or any other focus (frontend FocusPicker). Each comes
with a reason the phone shows in the mentor's language: {"focus", "reason", "params"}, or None if it has nothing
to say. When two point to the same focus, the phone shows it once with both reasons; when they disagree, the
mentor sees why and decides.

School priority: the school's learning data, the same rule as the school badge (services/focus.py).
Most needed for this teacher: teacher evidence only, so the school isn't counted twice. Each focus is scored on
  weak ratings     its items over the teacher's last RECENT_VISITS visits: no = 1, partly = 0.5, yes = 0
  follow-ups       its last RECENT_ACTIONS checked actions: not done = 1, partly done = 0.5, done = 0
  (both averaged over at least MIN_EVIDENCE, so a single bad rating counts less than a pattern)
and the reason is the bigger of the two. No visits yet, or nothing weak: no suggestion.
Not looked at recently: the focus with the longest gap since any of its items was rated (a general visit covers
every focus), shown only after NOT_RECENT_DAYS. First visit with the teacher: a general visit.

The weights are a first guess (see docs/feedback-3-4-visit-focus.md, parked: weights vs a fixed rule order).
"""

from datetime import date

from app.services.focus import suggest_focus

WEIGHTS = {"ratings": 0.6, "followups": 0.4}
RECENT_VISITS = 3
RECENT_ACTIONS = 3
MIN_EVIDENCE = 3  # average over at least this many ratings / actions, so one bad rating counts less than a pattern
NOT_RECENT_DAYS = 28  # parked: learn it per mentor from their own visit gaps

RATING_SCORE = {"no": 1.0, "partly": 0.5, "yes": 0.0}
RESULT_SCORE = {"not_done": 1.0, "partly": 0.5, "done": 0.0}
# The school badge's three areas, as visit focuses.
SCHOOL_AREA_FOCUS = {"literacy": "reading_writing", "numeracy": "early_maths", "general": "every_child"}


def suggest_visit_focus(visits, actions, school, focuses, today=None):
    """visits:  [{"date": "YYYY-MM-DD...", "ratings": [(need_area, "yes" | "partly" | "no"), ...]}], newest first
    actions: [{"need_area": ..., "result": "done" | "partly" | "not_done"}], checked actions, newest first
    school:  the school row (pct_reading_beginner, pct_numeracy_beginner)
    focuses: the checklist's visit focuses (knowledge.focuses_for), in checklist order
    """
    today = today or date.today()
    specific = [f for f in focuses if f["need_areas"]]
    return {
        "school_priority": school_priority(school),
        "most_needed": most_needed(visits, actions, specific),
        "not_recent": not_recent(visits, specific, today) if visits else reason("general", "first_visit"),
    }


def reason(focus, why, **params):
    return {"focus": focus, "reason": why, "params": params}


def school_priority(school):
    area = suggest_focus(school)["area"]
    if area == "literacy":
        return reason(SCHOOL_AREA_FOCUS[area], "school_reading", pct=school.get("pct_reading_beginner") or 0)
    if area == "numeracy":
        return reason(SCHOOL_AREA_FOCUS[area], "school_numeracy", pct=school.get("pct_numeracy_beginner") or 0)
    return reason(SCHOOL_AREA_FOCUS[area], "school_ok")


def most_needed(visits, actions, focuses):
    best = None
    for focus in focuses:
        areas = set(focus["need_areas"])
        ratings = [RATING_SCORE[r] for visit in visits[:RECENT_VISITS] for a, r in visit["ratings"] if a in areas]
        results = [RESULT_SCORE[x["result"]] for x in actions if x["need_area"] in areas][:RECENT_ACTIONS]
        parts = {
            "ratings": WEIGHTS["ratings"] * sum(ratings) / max(len(ratings), MIN_EVIDENCE),
            "followups": WEIGHTS["followups"] * sum(results) / max(len(results), MIN_EVIDENCE),
        }
        score = sum(parts.values())
        if score > 0 and (best is None or score > best[0]):  # ties keep checklist order
            best = (score, focus, parts, results)
    if best is None:
        return None

    _, focus, parts, results = best
    if parts["ratings"] >= parts["followups"]:
        recent = visits[:RECENT_VISITS]
        weak = sum(
            1 for visit in recent if any(a in focus["need_areas"] and r in ("partly", "no") for a, r in visit["ratings"])
        )
        return reason(focus["id"], "weak_ratings", weak=weak, visits=len(recent))
    return reason(focus["id"], "followups", not_done=sum(1 for x in results if x > 0), total=len(results))


def not_recent(visits, focuses, today):
    oldest = None
    for focus in focuses:
        areas = set(focus["need_areas"])
        seen = next((visit["date"] for visit in visits if any(a in areas for a, _ in visit["ratings"])), None)
        days = None if seen is None else (today - date.fromisoformat(seen[:10])).days
        gap = float("inf") if days is None else days
        if oldest is None or gap > oldest[0]:  # ties keep checklist order
            oldest = (gap, focus, days)
    if oldest is None or oldest[0] < NOT_RECENT_DAYS:
        return None
    _, focus, days = oldest
    if days is None:
        return reason(focus["id"], "never_seen")
    return reason(focus["id"], "not_seen", weeks=days // 7)

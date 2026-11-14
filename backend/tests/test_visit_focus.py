"""Visit focus suggestions: school priority, most needed for the teacher, and not looked at recently."""

from datetime import date

from app.services import knowledge
from app.services.visit_focus import suggest_visit_focus

FOCUSES = knowledge.visit_focuses()
TODAY = date(2026, 11, 15)
SCHOOL_OK = {"pct_reading_beginner": 10, "pct_numeracy_beginner": 10}


def visit(day, *ratings):
    return {"date": day, "ratings": list(ratings)}


def test_first_visit_school_priority_and_a_general_look():
    result = suggest_visit_focus([], [], {"pct_reading_beginner": 46, "pct_numeracy_beginner": 28}, FOCUSES, TODAY)
    assert result["school_priority"] == {"focus": "reading_writing", "reason": "school_reading", "params": {"pct": 46}}
    assert result["most_needed"] is None  # no teacher evidence yet
    assert result["not_recent"]["focus"] == "general"


def test_school_priority_follows_the_school_badge():
    numeracy = suggest_visit_focus([], [], {"pct_reading_beginner": 20, "pct_numeracy_beginner": 41}, FOCUSES, TODAY)
    assert numeracy["school_priority"]["focus"] == "early_maths"
    assert suggest_visit_focus([], [], SCHOOL_OK, FOCUSES, TODAY)["school_priority"]["reason"] == "school_ok"


def test_teacher_evidence_can_disagree_with_the_school():
    school = {"pct_reading_beginner": 46, "pct_numeracy_beginner": 10}
    visits = [
        visit("2026-11-10", ("concrete_maths", "no"), ("maths_reasoning", "partly"), ("early_reading", "yes")),
        visit("2026-10-20", ("concrete_maths", "no"), ("early_reading", "yes")),
    ]
    result = suggest_visit_focus(visits, [], school, FOCUSES, TODAY)
    assert result["school_priority"]["focus"] == "reading_writing"
    assert result["most_needed"] == {"focus": "early_maths", "reason": "weak_ratings", "params": {"weak": 2, "visits": 2}}


def test_a_pattern_of_weak_ratings_beats_one_bad_rating():
    visits = [
        visit("2026-11-10", ("early_reading", "no"), ("writing", "partly"), ("inclusion", "yes")),
        visit("2026-10-20", ("early_reading", "no"), ("concrete_maths", "no")),
    ]
    assert suggest_visit_focus(visits, [], SCHOOL_OK, FOCUSES, TODAY)["most_needed"]["focus"] == "reading_writing"


def test_actions_not_done_point_to_their_focus():
    visits = [visit("2026-11-10", ("concrete_maths", "yes"), ("early_reading", "yes"))]
    actions = [{"need_area": "concrete_maths", "result": "not_done"}] * 3
    most = suggest_visit_focus(visits, actions, SCHOOL_OK, FOCUSES, TODAY)["most_needed"]
    assert most == {"focus": "early_maths", "reason": "followups", "params": {"not_done": 3, "total": 3}}


def test_nothing_weak_means_no_teacher_suggestion():
    visits = [visit("2026-11-10", ("early_reading", "yes"))]
    assert suggest_visit_focus(visits, [], SCHOOL_OK, FOCUSES, TODAY)["most_needed"] is None


def test_not_recent_picks_the_longest_gap_after_four_weeks():
    every_area = [(area, "yes") for f in FOCUSES for area in f["need_areas"]]
    recent = [r for r in every_area if r[0] not in ("concrete_maths", "maths_reasoning")]
    visits = [visit("2026-11-10", *recent), visit("2026-09-20", *every_area)]
    assert suggest_visit_focus(visits, [], SCHOOL_OK, FOCUSES, TODAY)["not_recent"] == {
        "focus": "early_maths",
        "reason": "not_seen",
        "params": {"weeks": 8},
    }
    # Everything seen within 4 weeks: no "not recent" suggestion.
    assert suggest_visit_focus([visit("2026-11-10", *every_area)], [], SCHOOL_OK, FOCUSES, TODAY)["not_recent"] is None

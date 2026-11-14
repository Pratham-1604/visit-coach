"""Gap drivers: reuse known drivers, add new ones sparingly, and show the block officer only counts."""

import pytest

from app import config, db
from app.controllers import drivers
from app.services.block import aggregate_drivers


@pytest.fixture
def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "test.db")
    db.init_db()
    drivers.seed_drivers()


def test_known_driver_is_reused(fresh_db):
    assert drivers.resolve_driver("materials_missing", None) == "materials_missing"


def test_new_driver_with_an_existing_name_is_merged(fresh_db):
    assert drivers.resolve_driver("new", "Materials or books not available") == "materials_missing"
    assert drivers.resolve_driver("new", "") == "other"


def test_new_drivers_stop_at_the_cap(fresh_db):
    added = [drivers.resolve_driver("new", f"Reason number {n}") for n in range(10)]
    assert len(drivers.known_drivers()) == drivers.MAX_DRIVERS
    assert added[-1] == "other"


def test_only_weak_items_keep_a_driver_and_retry_replaces(fresh_db):
    school = db.execute("INSERT INTO schools (name, language) VALUES ('S', 'mr')")
    teacher = db.execute("INSERT INTO teachers (school_id, name, grade) VALUES (?, 'T', 1)", (school,))
    visit = db.execute(
        "INSERT INTO visits (school_id, teacher_id, language) VALUES (?, ?, 'mr')", (school, teacher)
    )
    rubric = {"tlm_use": "no", "home_language": "yes"}
    tags = [
        {"item_id": "tlm_use", "driver_id": "materials_missing", "evidence": "no counters"},
        {"item_id": "home_language", "driver_id": "time_pressure", "evidence": "x"},
    ]
    drivers.save_drivers(visit, tags, rubric)
    drivers.save_drivers(visit, tags, rubric)  # a retry must not duplicate
    assert [(d["item_id"], d["driver_id"]) for d in drivers.visit_drivers(visit)] == [("tlm_use", "materials_missing")]


def test_block_groups_drivers_by_checklist_area():
    labels = {"materials_missing": "Materials", "method_unclear": "Method", "time_pressure": "Time"}
    result = aggregate_drivers(
        {
            1: {("concrete_maths", "materials_missing"), ("early_reading", "method_unclear")},
            2: {("concrete_maths", "materials_missing"), ("concrete_maths", "time_pressure")},
            3: {("concrete_maths", "other")},
            4: {("feedback", "method_unclear")},  # the only school with a reason in this area
        },
        labels,
        ["early_reading", "concrete_maths", "feedback"],
        min_schools=2,
    )
    # early_reading and feedback have one school each: hidden, so no single school stands out.
    assert result["areas"] == [
        {
            "need_area": "concrete_maths",
            "schools": 3,
            "drivers": [{"driver_id": "materials_missing", "label": "Materials", "schools": 2}],
            "other_schools": 2,  # school 2 (time, only 1 school) and school 3 (other)
        }
    ]
    assert result["schools_with_drivers"] == 4

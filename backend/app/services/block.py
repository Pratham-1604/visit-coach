"""Block officer's view: where schools need support, and whether coaching is happening.

Pure functions over rows the controller reads. Only counts and averages come out:
no school, teacher, note or packet text.
"""

from collections import Counter
from datetime import datetime, timezone
from statistics import mean, median

# A need area is shown only if at least this many schools share it, so no single school stands out.
# 2 suits the 5-school demo block; a real block (20-30 schools) would use 5.
MIN_SCHOOLS = 2


def aggregate_needs(latest_need_by_school, labels, min_schools=MIN_SCHOOLS):
    """`latest_need_by_school`: {school_id: need_area of its latest approved packet}."""
    counts = Counter(latest_need_by_school.values())
    shown = [
        {"need_area": area, "label": labels.get(area, area), "schools": count}
        for area, count in counts.most_common()
        if count >= min_schools
    ]
    other = sum(count for count in counts.values() if count < min_schools)
    return {"needs": shown, "other_schools": other, "schools_with_packets": len(latest_need_by_school)}


def aggregate_drivers(latest_drivers_by_school, driver_labels, area_order, min_schools=MIN_SCHOOLS):
    """Why practices fall short, grouped by checklist area (the need areas the checklist is organised in).

    `latest_drivers_by_school`: {school_id: set of (need_area, driver_id)} from its latest approved visit, one
    pair per weak item. `area_order`: need area ids in checklist order.

    Counts schools, not visits or items, so one school with many weak items doesn't outweigh the rest. Within an
    area, a driver shared by fewer than `min_schools` schools (or 'other') is folded into that area's
    other_schools. An area is left out if fewer than `min_schools` schools have a reason in it.
    """
    pairs = Counter(pair for school in latest_drivers_by_school.values() for pair in set(school))
    areas = []
    for area in area_order:
        schools = [s for s in latest_drivers_by_school.values() if any(a == area for a, _ in s)]
        if len(schools) < min_schools:
            continue
        shown = sorted(
            (
                {"driver_id": driver, "label": driver_labels.get(driver, driver), "schools": count}
                for (a, driver), count in pairs.items()
                if a == area and count >= min_schools and driver != "other"
            ),
            key=lambda row: -row["schools"],
        )
        shown_ids = {row["driver_id"] for row in shown}
        other = sum(1 for s in schools if {d for a, d in s if a == area} - shown_ids)
        areas.append({"need_area": area, "schools": len(schools), "drivers": shown, "other_schools": other})
    areas.sort(key=lambda row: -row["schools"])  # stable: ties keep checklist order
    return {"areas": areas, "schools_with_drivers": len(latest_drivers_by_school)}


def compute_metrics(synced_visits, approved_packets, followups):
    """The five numbers promised in the proposal.

    synced_visits:    number of visits that reached the server
    approved_packets: [{observed_at, approved_at, edited, has_action}]
    followups:        [{status, teacher_rating}]
    """
    minutes = [
        (parse_time(p["approved_at"]) - parse_time(p["observed_at"])).total_seconds() / 60
        for p in approved_packets
        if p["observed_at"] and p["approved_at"]
    ]
    statuses = Counter(f["status"] for f in followups)
    ratings = [f["teacher_rating"] for f in followups if f["teacher_rating"]]

    return {
        "visits": synced_visits,
        "approved": len(approved_packets),
        "minutes_to_feedback": round(median(minutes)) if minutes else None,
        "pct_with_action": percent(sum(p["has_action"] for p in approved_packets), synced_visits),
        "followups_checked": len(followups),
        "pct_done": percent(statuses["done"], len(followups)),
        "pct_partly": percent(statuses["partly"], len(followups)),
        "pct_edited": percent(sum(p["edited"] for p in approved_packets), len(approved_packets)),
        "avg_usefulness": round(mean(ratings), 1) if ratings else None,
    }


def percent(part, whole):
    return round(100 * part / whole) if whole else None


def parse_time(value):
    """Times come as phone ISO strings ('...Z') or SQLite UTC strings ('2026-10-25 09:30:00')."""
    moment = datetime.fromisoformat(value.replace(" ", "T"))
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)

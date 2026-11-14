"""Synthetic demo data: 5 Maharashtra schools in one block (Haveli, Pune) with a few weeks of visit history.

No real teachers or children. School numbers are made up.
Seeding runs only on an empty database; delete backend/data/visitcoach.db to reseed.

History per teacher (two per school):
- an older visit (about a month ago): approved, and its action checked at the newer visit
- a newer visit (last week or two): approved, its action still open, so the next visit can check it
Sunita Pawar (Wagholi, the demo teacher) also has a visit two months ago. Her three visits are by two
different mentors, so the demo shows the coaching history carrying over when the mentor changes.
Hindi and Tamil stay supported in the code (rubric, packets, teacher page) as the next states.

The newer visits' need areas are set per school, so the block view shows
"3 of 5 schools need support: Children reading for themselves".
"""

import json
import random
from datetime import datetime, timedelta, timezone

from app import db
from app.controllers.auth import create_user
from app.services import knowledge

SCHOOLS = [
    # name, village, language, % Beginner in literacy, % Beginner in numeracy
    ("ZP Primary School Wagholi", "Wagholi", "mr", 46, 28),
    ("ZP Primary School Lonikand", "Lonikand", "mr", 31, 39),
    ("ZP Primary School Kesnand", "Kesnand", "mr", 22, 18),
    ("ZP Primary School Lohegaon", "Lohegaon", "mr", 52, 35),
    ("ZP Primary School Avhalwadi", "Avhalwadi", "mr", 38, 41),
]

TEACHERS = [
    # school index, name, grade
    (0, "Sunita Pawar", 1),
    (0, "Rahul Jadhav", 2),
    (1, "Meena Shinde", 2),
    (1, "Asha Kulkarni", 1),
    (2, "Anil Kale", 3),
    (2, "Pooja Deshmukh", 1),
    (3, "Kavita Sonawane", 2),
    (3, "Ganesh Kamble", 1),
    (4, "Lata Bhise", 2),
    (4, "Mahesh Bhosale", 3),
]

# Kendra Pramukhs (cluster mentors) who made the past visits. The demo mentor is someone new.
MENTORS = ["Vandana Joshi", "Kiran Bhagat"]
DEMO_MENTOR = "Sachin Gore"

# Demo logins: username, password, name, role. Shown on the login screen; for the prototype only.
DEMO_USERS = [
    ("sachin", "sachin123", DEMO_MENTOR, "mentor"),
    ("vandana", "vandana123", "Vandana Joshi", "mentor"),
    ("officer", "officer123", "Block Education Officer, Haveli", "officer"),
    ("admin", "admin123", "SCERT Maharashtra (state admin)", "admin"),
]

# need area -> (rubric item, practice) used for seeded packets.
NEEDS = {
    "early_reading": ("children_read", "paired_reading"),
    "concrete_maths": ("concrete_first", "bead_sharing"),
    "inclusion": ("every_child_turn", "name_sticks"),
    "writing": ("own_writing", "shared_writing"),
}

# Latest need area per school, in school order: 3 reading, 2 maths.
LATEST_NEEDS = [
    "early_reading",   # Wagholi
    "early_reading",   # Lonikand
    "concrete_maths",  # Kesnand
    "early_reading",   # Lohegaon
    "concrete_maths",  # Avhalwadi
]

# Why the latest visits' weak items fell short, per school (gap drivers, controllers/drivers.py). The first
# driver explains the priority item; a second one, if given, explains "every child gets a turn" (rated partly).
# The block view, grouped by checklist area, then shows: reading → teacher unsure of the method (training);
# concrete maths → no materials (supply); every child takes part → large or multi-grade class (staffing).
SECOND_DRIVER_ITEM = "every_child_turn"
LATEST_DRIVERS = [
    ("method_unclear", "large_or_multigrade"),  # Wagholi
    ("materials_missing",),                    # Lonikand: no reading books
    ("materials_missing",),                    # Kesnand: no counters
    ("method_unclear", "large_or_multigrade"),  # Lohegaon
    ("materials_missing",),                    # Avhalwadi
]
DRIVER_EVIDENCE = {
    "method_unclear": "Answer: teacher not sure how to run it",
    "large_or_multigrade": "Answer: 40+ children, two grades together",
    "materials_missing": "Answer: no materials in class",
}

# Sunita's latest visit: the mentor answered one end-of-visit question.
DEMO_PROBES = [
    {
        "item_id": "children_read",
        "question": "Why did children not read on their own?",
        "answer": "Teacher not sure how to run it",
        "source": "ai",
    }
]

# The agreed action and how to check it, in the teacher's language (what the next-visit card shows).
FOLLOW_UPS = {
    "paired_reading": {
        "mr": ("पुढच्या भेटीपर्यंत रोज ५ मिनिटे त्या दिवसाच्या पाठातून जोडीने वाचन घेणे.",
               "पुढच्या भेटीत कोणत्याही तीन मुलांना त्या दिवसाच्या पाठातील एक ओळ वाचायला सांगणे."),
        "hi": ("अगली मुलाक़ात तक हर दिन 5 मिनट उस दिन के पाठ से जोड़ी में पढ़ना।",
               "अगली बार किन्हीं तीन बच्चों से उस दिन के पाठ की एक पंक्ति पढ़वाना।"),
        "ta": ("அடுத்த வருகை வரை தினமும் 5 நிமிடம் அன்றைய பாடத்திலிருந்து இணையாகப் படித்தல்.",
               "அடுத்த முறை ஏதேனும் மூன்று குழந்தைகளை அன்றைய பாடத்திலிருந்து ஒரு வரி படிக்கச் சொல்லுதல்."),
        "en": ("Until the next visit, 5 minutes of paired reading every day from that day's lesson.",
               "At the next visit, ask any three children to read one line from that day's lesson."),
    },
    "bead_sharing": {
        "mr": ("गणिताच्या तासाला रोज काड्या किंवा मणी मुलांच्या हातात देऊन वाटणीचे प्रश्न सोडवणे.",
               "पुढच्या भेटीत गणिताच्या तासाला काड्या किंवा मणी मुलांच्या बाकांवर आहेत का ते पाहणे."),
        "hi": ("गणित के पीरियड में हर दिन तीलियाँ या मोती बच्चों के हाथ में देकर बाँटने के सवाल हल करवाना।",
               "अगली बार देखना कि गणित के पीरियड में तीलियाँ या मोती बच्चों की मेज़ों पर हैं या नहीं।"),
        "ta": ("கணக்கு வகுப்பில் தினமும் குச்சிகள் அல்லது மணிகளைக் குழந்தைகள் கையில் கொடுத்துப் பகிர்வுக் கணக்குகள் செய்தல்.",
               "அடுத்த முறை கணக்கு வகுப்பில் குச்சிகள் அல்லது மணிகள் குழந்தைகளின் மேசைகளில் உள்ளனவா என்று பார்த்தல்."),
        "en": ("Every day in the maths period, give children sticks or beads in their hands to solve sharing problems.",
               "At the next visit, check whether sticks or beads are on the children's desks in the maths period."),
    },
    "name_sticks": {
        "mr": ("प्रश्न विचारताना नावाच्या काड्या वापरून रोज वेगवेगळ्या मुलांना संधी देणे.",
               "पुढच्या भेटीत नावाच्या काड्या वापरल्या जातात का आणि मागच्या बाकावरच्या मुलांना संधी मिळते का ते पाहणे."),
        "hi": ("सवाल पूछते समय नाम की पर्चियों से हर दिन अलग-अलग बच्चों को मौका देना।",
               "अगली बार देखना कि नाम की पर्चियाँ इस्तेमाल हो रही हैं और पीछे बैठे बच्चों को भी बारी मिल रही है।"),
        "ta": ("கேள்வி கேட்கும்போது பெயர்க் குச்சிகளைப் பயன்படுத்தி தினமும் வெவ்வேறு குழந்தைகளுக்கு வாய்ப்பு தருதல்.",
               "அடுத்த முறை பெயர்க் குச்சிகள் பயன்படுத்தப்படுகின்றனவா, பின் வரிசைக் குழந்தைகளுக்கும் வாய்ப்பு கிடைக்கிறதா என்று பார்த்தல்."),
        "en": ("When asking questions, use name sticks to give different children a turn every day.",
               "At the next visit, see whether name sticks are used and children in the back rows also get a turn."),
    },
    "shared_writing": {
        "mr": ("आठवड्यातून तीन वेळा मुलांनी फळ्यावरून न उतरवता स्वतःचे एक वाक्य लिहिणे.",
               "पुढच्या भेटीत तीन मुलांच्या वह्यांमध्ये त्यांनी स्वतः लिहिलेली वाक्ये पाहणे."),
        "hi": ("हफ़्ते में तीन बार बच्चे बोर्ड से उतारे बिना अपना एक वाक्य खुद लिखें।",
               "अगली बार तीन बच्चों की कॉपियों में उनके खुद लिखे वाक्य देखना।"),
        "ta": ("வாரத்தில் மூன்று முறை குழந்தைகள் கரும்பலகையிலிருந்து பார்த்து எழுதாமல், தாங்களே ஒரு வாக்கியம் எழுதுதல்.",
               "அடுத்த முறை மூன்று குழந்தைகளின் நோட்டுகளில் அவர்களே எழுதிய வாக்கியங்களைப் பார்த்தல்."),
        "en": ("Three times a week, children write one sentence of their own, not copied from the board.",
               "At the next visit, look in three children's notebooks for sentences they wrote themselves."),
    },
}


def seed_users():
    """Add any missing demo user. Separate from the schools, so older databases get new demo users too."""
    for username, password, name, role in DEMO_USERS:
        if not db.query_one("SELECT id FROM users WHERE username = ?", (username,)):
            create_user(username, password, name, role)


def seed_if_empty():
    if db.query_one("SELECT id FROM schools LIMIT 1"):
        return

    school_ids = [
        db.execute(
            "INSERT INTO schools (name, village, language, pct_reading_beginner, pct_numeracy_beginner)"
            " VALUES (?, ?, ?, ?, ?)",
            school,
        )
        for school in SCHOOLS
    ]

    teachers = [
        (
            school_index,
            name,
            db.execute(
                "INSERT INTO teachers (school_id, name, grade) VALUES (?, ?, ?)",
                (school_ids[school_index], name, grade),
            ),
        )
        for school_index, name, grade in TEACHERS
    ]

    seed_history(school_ids, teachers)


def seed_history(school_ids, teachers):
    rng = random.Random(7)  # same history every time
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)

    for index, name, teacher_id in teachers:
        school_id = school_ids[index]
        language = SCHOOLS[index][2]
        demo_teacher = name == "Sunita Pawar"
        older_seen = today - timedelta(days=rng.randint(28, 40), hours=-rng.randint(4, 7))
        newer_seen = today - timedelta(days=rng.randint(4, 12), hours=-rng.randint(4, 7))
        # Mentors change between visits at some schools, as they do in real clusters.
        older_mentor, newer_mentor = rng.choice(MENTORS), rng.choice(MENTORS)

        if demo_teacher:  # one more visit, two months ago
            oldest_seen = today - timedelta(days=62, hours=-5)
            oldest = add_visit(rng, school_id, teacher_id, language, "inclusion", oldest_seen, "Kiran Bhagat")
            check_action(rng, oldest, older_seen, "done")
            older_mentor, newer_mentor = "Kiran Bhagat", "Vandana Joshi"

        older = add_visit(rng, school_id, teacher_id, language, rng.choice(list(NEEDS)), older_seen, older_mentor)
        newer = add_visit(rng, school_id, teacher_id, language, LATEST_NEEDS[index], newer_seen, newer_mentor)
        seed_visit_drivers(newer, NEEDS[LATEST_NEEDS[index]][0], LATEST_DRIVERS[index])
        if demo_teacher:
            db.execute("UPDATE visits SET probes_json = ? WHERE id = ?", (json.dumps(DEMO_PROBES), newer))

        # The older visit's action was checked at the newer visit.
        check_action(rng, older, newer_seen, "partly" if demo_teacher else None)


def seed_visit_drivers(visit_id, priority_item, drivers):
    """Tag the priority item (always rated 'no') with the first driver, and SECOND_DRIVER_ITEM with the second."""
    if len(drivers) > 1:
        rubric = json.loads(db.query_one("SELECT rubric_json FROM visits WHERE id = ?", (visit_id,))["rubric_json"])
        rubric[SECOND_DRIVER_ITEM] = "partly"
        db.execute("UPDATE visits SET rubric_json = ? WHERE id = ?", (json.dumps(rubric), visit_id))
    for item_id, driver_id in zip([priority_item, SECOND_DRIVER_ITEM], drivers):
        db.execute(
            "INSERT INTO visit_drivers (visit_id, item_id, driver_id, evidence) VALUES (?, ?, ?, ?)",
            (visit_id, item_id, driver_id, DRIVER_EVIDENCE[driver_id]),
        )


def check_action(rng, visit_id, checked, status=None):
    status = status or rng.choices(["done", "partly", "not_done"], weights=[55, 30, 15])[0]
    db.execute(
        "INSERT INTO followups (visit_id, status, note, teacher_rating, checked_at) VALUES (?, ?, ?, ?, ?)",
        (visit_id, status, "", rng.choices([3, 4, 5], weights=[2, 5, 3])[0], sql_time(checked)),
    )


# How often mentors rate each item yes / partly / no / not rated in the demo history (default for the rest),
# so the state admin's checklist review has patterns to find: print-rich classrooms and home language are
# met almost everywhere (retire the item or raise the bar?), and "children explain their thinking" is
# often left unrated (hard to see in one visit?).
TYPICAL_RATINGS = {
    "print_rich": (93, 5, 2, 0),
    "home_language": (97, 2, 1, 0),
    "explain_thinking": (3, 5, 5, 87),
    "daily_life_maths": (20, 25, 20, 35),
}
DEFAULT_RATINGS = (35, 30, 25, 10)

# Problems mentors keep writing down that no checklist item covers: the checklist review asks Claude to
# find them and suggest new items for the next version.
RECURRING_NOTES = [
    "No drinking water in the school since last week; several children went home at break and did not come back.",
    "अनेक मुले ऊसतोडणीसाठी पालकांसोबत गेली आहेत, आज वर्गात फक्त अर्धी हजेरी होती.",
    "Two children from a migrant family speak only Kannada at home and sat silent through the whole lesson.",
    "Teacher was on BLO election duty two days this week, so Grade 1 and 2 were sitting together with no plan.",
    "पाठ्यपुस्तके अजून आलेली नाहीत; मुले जुन्या फाटलेल्या पुस्तकांतून वाचत आहेत.",
    "Reading corner books are locked in the cupboard; children are not allowed to take them.",
    "Children who missed many days this month could not follow the lesson and nobody helped them catch up.",
]


def seed_ratings(rng, subject, priority_item):
    """Ratings for every checklist item of the subject; the visit's priority item is always 'no'."""
    ratings = {}
    for item in knowledge.rubric()["items"]:
        if item["subject"] not in ("both", subject):
            continue
        if item["id"] == priority_item:
            ratings[item["id"]] = "no"
            continue
        weights = TYPICAL_RATINGS.get(item["id"], DEFAULT_RATINGS)
        rating = rng.choices(["yes", "partly", "no", None], weights=weights)[0]
        if rating:
            ratings[item["id"]] = rating
    return ratings


def seed_note(rng):
    """About half the visits have a typed note about one recurring problem."""
    return rng.choice(RECURRING_NOTES) if rng.random() < 0.5 else ""


def add_visit(rng, school_id, teacher_id, language, need_area, observed, mentor):
    rubric_item, practice_id = NEEDS[need_area]
    subject = "numeracy" if need_area == "concrete_maths" else "literacy"
    approved = observed + timedelta(minutes=rng.randint(25, 240))

    # A separate random source, so adding ratings and notes doesn't change the rest of the demo history.
    # Keyed on days ago, not the date, so the checklist review shows the same patterns whatever day it is.
    days_ago = (datetime.now(timezone.utc).date() - observed.date()).days
    detail_rng = random.Random(f"{teacher_id}-{days_ago}")
    visit_id = db.execute(
        "INSERT INTO visits (client_id, school_id, teacher_id, subject, language, rubric_json, typed_note,"
        " visit_focus, mentor_name, observed_at, status, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'approved', ?)",
        (
            f"seed-{teacher_id}-{observed:%Y%m%d}",
            school_id,
            teacher_id,
            subject,
            language,
            json.dumps(seed_ratings(detail_rng, subject, rubric_item)),
            seed_note(detail_rng),
            focus_of(need_area),  # the past mentor focused on the area they then coached on
            mentor,
            observed.strftime("%Y-%m-%dT%H:%M:%SZ"),
            sql_time(observed),
        ),
    )

    packet = seed_packet(rubric_item, practice_id, language, need_area)
    edited = None
    if rng.random() < 0.35:  # about a third of mentors changed something before approving
        edited = json.dumps({**packet, "strength": packet["strength"] + " (edited by the mentor)"}, ensure_ascii=False)
    db.execute(
        "INSERT INTO packets (visit_id, original_json, edited_json, share_token, approved_at, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (
            visit_id,
            json.dumps(packet, ensure_ascii=False),
            edited,
            f"seed{visit_id}",
            sql_time(approved),
            sql_time(observed + timedelta(minutes=1)),
        ),
    )
    return visit_id


def focus_of(need_area):
    """The visit focus that covers a need area."""
    return next(f["id"] for f in knowledge.visit_focuses() if need_area in f["need_areas"])


def seed_packet(rubric_item, practice_id, language, need_area):
    """A complete packet built from the practice library. Only the action lines are in the teacher's language."""
    practice = knowledge.practices()[practice_id]
    follow_up, follow_up_check = FOLLOW_UPS[practice_id][language]
    follow_up_en, follow_up_check_en = FOLLOW_UPS[practice_id]["en"]
    source_ids = practice["source_ids"][:3]
    return {
        "strength": "Demo data: the teacher's read-aloud held the children's attention.",
        "priority_rubric_item": rubric_item,
        "priority": f"Demo data: work on \"{knowledge.rubric_items()[rubric_item]['text']['en']}\".",
        "practice_id": practice_id,
        "practice_steps": practice["steps"],
        "materials": practice["materials"],
        "demo_script": practice["demo_tip"],
        "follow_up": follow_up,
        "follow_up_check": follow_up_check,
        "follow_up_en": follow_up_en,
        "follow_up_check_en": follow_up_check_en,
        "evidence": ["Demo data, not a real visit."],
        "english_gloss": f"Demo data. Priority: {practice['title']}.",
        "grounded_in": source_ids,
        "need_area": need_area,
        "sources": [knowledge.source_label(source_id) for source_id in source_ids],
    }


def sql_time(moment):
    """The format SQLite's CURRENT_TIMESTAMP uses (UTC), so seeded and real rows sort together."""
    return moment.strftime("%Y-%m-%d %H:%M:%S")

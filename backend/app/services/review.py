"""'Did I miss anything?': before the mentor ends a visit, Claude reads the checklist taps and notes together.

It looks for a rating that the notes contradict, something important in the notes that no checklist item
captures, and a short "why?" question with tappable answers for every item rated partly/no.
One quick call (effort low); nothing is stored here. The phone keeps the answers and syncs them with the visit.
"""

from pydantic import BaseModel, Field

from app.services import llm
from app.services.packet import LANGUAGES, subject_text


class Mismatch(BaseModel):
    item_id: str = Field(description="Id of the checklist item whose rating the notes contradict")
    notes_say: str = Field(description="What the notes say about it, short, in the requested language")
    suggestion: str = Field(description="What to re-check or change before ending, one sentence, in the requested language")


class Missed(BaseModel):
    point: str = Field(description="An important observation in the notes that no checklist item captures, in the requested language")
    why: str = Field(description="Why it matters for the children, one sentence, in the requested language")


class Probe(BaseModel):
    item_id: str = Field(description="Id of the checklist item the question is about")
    question: str = Field(description="One short question, at most 12 words, in the requested language")
    quick_answers: list[str] = Field(
        description="2-3 likely answers the mentor can tap, each at most 6 words, in the requested language"
    )


class VisitReview(BaseModel):
    mismatches: list[Mismatch] = Field(description="Ratings the notes contradict. Empty if none.")
    missed: list[Missed] = Field(description="Important points from the notes the checklist doesn't capture. Empty if none.")
    probes: list[Probe] = Field(
        description="One short 'why?' question for every item rated partly or no, most useful first. Empty if none."
    )


INSTRUCTIONS = """You help a cluster mentor (Kendra Pramukh) finish a classroom observation in an Indian government \
primary school, Grades 1-3. Before the mentor leaves the class, you compare the checklist ratings with the \
mentor's notes so that no critical point is missed.

Report only:
- mismatches: a checklist rating that the notes clearly contradict (e.g. rated "yes" for every child getting a \
turn, but the notes say only the front rows answered). Use the exact item ids given.
- missed: something important in the notes that no checklist item captures, especially child safety, \
attendance, missing materials or a child who needs extra help.
- probes: one short question for EVERY item rated "no" or "partly", so the mentor can say why with one tap \
("Why were the number cards not used?"). Put first the items whose reason the notes don't give and that matter \
most for the children; items the notes already explain go last. quick_answers are the 2-3 most likely reasons for \
that item in a government classroom, e.g. "No materials in class", "Not enough time", "Teacher not sure how"; if \
the notes already give the reason, make it the first quick answer. Never ask about an item rated "yes" or not \
rated, and never ask about the same item twice.

Be brief and specific. Never invent observations that are not in the notes. If the notes are empty or say \
nothing new, return empty lists. Never use children's names. Write every text field in the language you are \
asked to use, in simple words."""


def review_visit(items, rubric, notes, grade, subject, language):
    """items: {id: checklist item}; rubric: {id: yes/partly/no}. Returns a VisitReview (dict)."""
    lines = [
        f"Write in: {LANGUAGES.get(language, language)}",
        f"Class: Grade {grade}, subject observed: {subject_text(subject)}",
        "",
        "Checklist (id: wording -> rating):",
    ]
    for item_id, item in items.items():
        lines.append(f"- {item_id}: {item['text']['en']} -> {rubric.get(item_id, 'not rated')}")
    lines += ["", "Mentor's notes:", notes.strip() or "(none)"]

    review, _usage = llm.parse(INSTRUCTIONS, "\n".join(lines), VisitReview, effort="low", max_tokens=8000)
    data = review.model_dump()
    # Only keep mismatches about items that are really on this checklist.
    data["mismatches"] = [m for m in data["mismatches"] if m["item_id"] in items]
    probes, seen = [], set()
    for probe in data["probes"]:
        if probe["item_id"] in items and probe["item_id"] not in seen and rubric.get(probe["item_id"]) in ("partly", "no"):
            seen.add(probe["item_id"])
            probe["quick_answers"] = probe["quick_answers"][:3]
            probes.append(probe)
    data["probes"] = probes  # the phone adds a plain question for any weak item Claude left out
    return data

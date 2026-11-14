"""Turn one classroom visit (rubric taps + voice-note transcripts) into a coaching packet.

Every packet is grounded in the FLN knowledge pack (services/knowledge.py) and cites
passage ids from it. The server checks the citations and the chosen rubric item and
practice; if something is off it asks Claude once more.

Try it from the CLI (from backend/, needs ANTHROPIC_API_KEY in .env):
    uv run python -m app.services.packet            # synthetic demo visit
    uv run python -m app.services.packet --twice    # second call should hit the prompt cache
"""

import json
import re
import sys

from pydantic import BaseModel, Field

from app.services import knowledge, llm

LANGUAGES = {"mr": "Marathi", "hi": "Hindi", "ta": "Tamil", "en": "English"}


def covers(subject, item):
    """True if a visit of this subject rates the checklist item. New visits are 'both': the whole checklist."""
    return subject == "both" or item["subject"] in ("both", subject)


def subject_text(subject):
    """The subject observed, for Claude."""
    return "literacy and numeracy" if subject == "both" else subject


class DriverTag(BaseModel):
    item_id: str = Field(description="Id of a rubric item rated partly or no")
    driver_id: str = Field(description="Id of the closest known driver, or 'new' only if none of them fits at all")
    new_driver_label: str | None = Field(
        default=None, description="Only when driver_id is 'new': a general 2-5 word English name, e.g. 'No reading books'"
    )
    evidence: str = Field(description="For the mentor, plain English: the few words from the notes or answers it rests on")


class CoachingPacket(BaseModel):
    strength: str = Field(description="One specific thing that went well, with what the mentor saw. Teacher's language.")
    priority_rubric_item: str = Field(description="The ONE rubric item id to work on next")
    priority: str = Field(description="What to change and why it matters for children, 2-3 sentences. Teacher's language.")
    practice_id: str = Field(description="Practice library id used, or 'custom' if none fits")
    practice_steps: list[str] = Field(description="3-5 steps for a 5-minute practice tomorrow. Teacher's language.")
    materials: list[str] = Field(description="Materials found in a government classroom. Teacher's language.")
    demo_script: str = Field(description="What the mentor says and does in a 2-minute demo during the debrief. Teacher's language.")
    follow_up: str = Field(description="The one action the teacher agrees to try before the next visit. Teacher's language.")
    follow_up_check: str = Field(description="How the mentor will check it on the next visit. Teacher's language.")
    follow_up_en: str = Field(description="For the mentor: follow_up translated into plain English.")
    follow_up_check_en: str = Field(description="For the mentor: follow_up_check translated into plain English.")
    evidence: list[str] = Field(
        description="For the mentor, in plain English: observations or short quotes from the notes (quotes may stay "
        "in their original language) that support the priority. Name rubric items by their wording, not ids."
    )
    english_gloss: str = Field(
        description="For the mentor, in plain English: 2-3 sentence summary of the packet. Name rubric items by their "
        "wording, not ids. If the notes were thin, say what is missing."
    )
    grounded_in: list[str] = Field(
        description="The 2-4 grounding passage ids from the knowledge pack that most directly support the advice"
    )
    drivers: list[DriverTag] = Field(
        description="For the block officer: why each item rated partly/no fell short, where the notes or the mentor's "
        "answers say why. Leave an item out if the reason isn't stated. Empty if none."
    )


# The parts of a packet the teacher reads. Everything else is for the mentor only.
TEACHER_FIELDS = ("strength", "priority", "practice_steps", "materials", "demo_script", "follow_up", "follow_up_check")

# A note addressed to the mentor (CRP), e.g. "[Mentor: add an example here]". Must never reach the teacher.
# A bare "Mentor:" is allowed: the demo script may be written as dialogue ("Mentor: Let's try it together").
CRP_NOTE = re.compile(r"\[\s*(CRP|mentor)\b|\bCRP\s*:", re.IGNORECASE)


INSTRUCTIONS = """You are VisitCoach, a coaching assistant for cluster mentors (Kendra Pramukhs in Maharashtra, also \
called CRPs) in Indian government primary schools. A mentor has just observed a Grade 1-3 foundational literacy or numeracy lesson. You turn their \
rubric taps and voice notes into a short coaching packet that the mentor reviews, edits and then shares with the teacher.

Coaching rules:
- Start from a real strength the mentor saw. Be specific: name what the teacher did and how children responded.
- Pick exactly ONE priority: the rubric item that would most help children learn, preferring items rated "no" or \
"partly" that the notes back up. Do not list other weaknesses.
- Never score, grade or rank the teacher. This is coaching between colleagues, not inspection.
- The practice must take about 5 minutes, use only materials a government classroom has, and suit the class. \
Prefer a practice from the library and adapt it to the lesson the mentor saw; use "custom" only if none fits.
- The demo script is what the mentor will say and do with the teacher in 2 minutes; write it as spoken words and actions.
- The follow-up is one small, checkable action, with a simple way for the mentor to check it next visit.
- If coaching history is given, treat it as one continuing plan, even when earlier visits were by other mentors. Mention progress on the most recent action where the notes allow. Never set again an action that was already done; if an action was not done, make the new one smaller and easier rather than repeating it.
- If several grades sit together, choose a practice that works across levels (e.g. group children by level, or pair an older child with a younger one) and say in practice_steps how to split the class. Fit the practice to the number of children present.
- Rubric taps and notes can disagree. Trust the specific detail in the notes, and mention the mismatch in evidence.
- If the notes are too thin to support a point, never invent observations: keep the teacher's text general and say \
what is missing in english_gloss.
- strength, priority, practice_steps, materials, demo_script, follow_up and follow_up_check are shared with the \
teacher. Write them in the teacher's language, in simple everyday words a teacher would use. Never put notes, \
questions or placeholders meant for the mentor in them (nothing like "[Mentor: add an example]").
- Use wording that does not depend on the gender of the mentor or the teacher (plural, polite or passive forms). Never \
write alternatives such as "करूँगा/करूँगी".
- Never use children's names, not even made-up ones. Say "one child", "the first child", "a child in the back row".
- evidence and english_gloss are for the mentor: write them in plain English. Name rubric items by their wording, \
never by their ids.
- follow_up_en and follow_up_check_en are faithful English translations of follow_up and follow_up_check, for a \
mentor who doesn't read the teacher's language. Translate; don't add or drop anything.
- Keep priority_rubric_item and practice_id exactly as the ids given.
- The teachers are in Maharashtra. If a Maharashtra passage (ids starting with "mh-") supports the advice, include it in grounded_in, next to the national NIPUN Bharat / NCF passages.
- The mentor may have answered short "why?" questions about weak ratings. They are the mentor's own diagnosis: \
use them as the starting point of the feedback.
  - For the priority item, the practice, demo, follow_up and follow_up_check must address the stated reason: \
materials missing → use stones, sticks, cards or things children bring; teacher unsure of the method → a smaller \
first step and show it in the demo; large or multi-grade class → pairs or groups; not enough time → fit it into \
an existing part of the lesson. follow_up_check should let the next mentor see whether that reason is still in the way.
  - Quote the priority item's answer in evidence. In english_gloss, add one short sentence naming the reasons \
given for the other weak items, so the mentor can pick them up at a later visit.
  - Never suggest something the answers show the teacher already does.
- If a visit focus is given, pick priority_rubric_item from its need areas or from the areas the mentor also \
rated outside it. Go beyond them only if the notes show something clearly more urgent, and then say why in \
english_gloss.
- If the coaching history says why the last focus fell short, check the notes for whether that has changed \
(e.g. materials now in class) and build on it.
- drivers are for the block officer's support planning, never shown to the teacher. For each item rated partly or \
no whose reason is stated in the notes or answers, pick the closest known driver id. Reuse a known driver whenever \
it roughly fits; use "new" with a short general name only when none fits at all. Never guess a reason that isn't \
stated.
- grounded_in lists the 2-4 passage ids from the "Grounding passages" section below that most directly support \
your advice."""


def system_prompt():
    return f"{INSTRUCTIONS}\n\n{knowledge.pack_text()}"


def visit_prompt(visit):
    """The per-visit part of the request (everything that changes between calls)."""
    items = visit.get("checklist") or knowledge.rubric_items()
    language = LANGUAGES.get(visit["language"], visit["language"])
    lines = [
        f"Teacher's language: {language}",
        f"Class: {visit['grade']}",
        f"Subject observed: {subject_text(visit['subject'])}",
    ]
    if visit.get("grades_together") and len(visit["grades_together"]) > 1:
        grades = ", ".join(str(grade) for grade in visit["grades_together"])
        lines.append(f"Grades sitting together in this class: {grades} (multi-grade)")
    if visit.get("children_present"):
        lines.append(f"Children present: {visit['children_present']}")
    focus = visit.get("visit_focus")
    if focus:
        lines.append(f"Visit focus chosen by the mentor: {focus['label']} (need areas: {', '.join(focus['need_areas'])})")
        if focus["widened"]:
            lines.append(f"The mentor also rated items outside the focus, in: {', '.join(focus['widened'])}")
    lines += ["", "Rubric taps:"]
    for item_id, rating in visit.get("rubric", {}).items():
        if item_id in items:
            lines.append(f"- {item_id} ({items[item_id]['text']['en']}): {rating}")

    # A state may have uploaded its own checklist: then the ids differ from the knowledge pack's rubric.
    if set(items) - set(knowledge.rubric_items()):
        lines += ["", "The state's checklist used in this visit (priority_rubric_item must be one of these ids):"]
        lines += [f"- {item_id}: {item['text']['en']}" for item_id, item in items.items()]

    lines += ["", "Mentor voice notes (transcripts, may be code-mixed):"]
    notes = [note for note in visit.get("notes", []) if note.strip()]
    lines += [f"{n}. {note}" for n, note in enumerate(notes, 1)] or ["(none)"]

    probes = [probe for probe in visit.get("probes", []) if (probe.get("answer") or "").strip()]
    if probes:
        lines += ["", "Mentor's answers to short 'why?' questions at the end of the visit:"]
        for probe in probes:
            item = items.get(probe.get("item_id") or "")
            about = f"{item['text']['en']} ({visit.get('rubric', {}).get(probe['item_id'], 'not rated')}): " if item else ""
            lines.append(f"- {about}{probe['question']} → {probe['answer']}")

    drivers = visit.get("known_drivers") or {}
    lines += ["", "Known drivers (reuse one of these ids in drivers):"]
    lines += [f"- {driver_id}: {label}" for driver_id, label in drivers.items()] or ["(none yet)"]

    if visit.get("previous_actions"):
        lines += ["", "Coaching history with this teacher (most recent first, possibly from other mentors):"]
        lines += [f"- {action}" for action in visit["previous_actions"]]

    lines += ["", "Write the coaching packet."]
    return "\n".join(lines)


def check_packet(packet, items=None):
    """Return a list of problems with Claude's packet (empty list = fine). items: the visit's checklist."""
    problems = []
    if packet.priority_rubric_item not in (items or knowledge.rubric_items()):
        problems.append(f"priority_rubric_item '{packet.priority_rubric_item}' is not a rubric item id")
    if packet.practice_id != "custom" and packet.practice_id not in knowledge.practices():
        problems.append(f"practice_id '{packet.practice_id}' is not in the practice library")
    unknown = [pid for pid in packet.grounded_in if pid not in knowledge.passages()]
    if unknown:
        problems.append(f"grounded_in has unknown passage ids: {', '.join(unknown)}")
    if not packet.grounded_in:
        problems.append("grounded_in is empty")
    for field in crp_notes_in(packet.model_dump()):
        problems.append(f"{field} is shared with the teacher but contains a note for the mentor; move it to english_gloss")
    return problems


def crp_notes_in(packet):
    """Teacher-facing fields that still contain a note meant for the mentor."""
    found = []
    for field in TEACHER_FIELDS:
        value = packet.get(field) or ""
        text = " ".join(value) if isinstance(value, list) else value
        if CRP_NOTE.search(text):
            found.append(field)
    return found


def readable_ids(text, items=None):
    """Swap rubric ids (e.g. children_read) for their wording, in text meant for the mentor."""
    for item_id, item in (items or knowledge.rubric_items()).items():
        text = re.sub(rf"\b{item_id}\b", f'"{item["text"]["en"]}"', text)
    return text


def generate_packet(visit):
    """Build a coaching packet for one visit. Returns (packet dict, usage list)."""
    system = system_prompt()
    user = visit_prompt(visit)
    items = visit.get("checklist")
    packet, usage = llm.parse(system, user, CoachingPacket)
    usages = [usage]

    problems = check_packet(packet, items)
    if problems:
        retry = f"{user}\n\nYour previous packet had problems; fix them:\n- " + "\n- ".join(problems)
        packet, usage = llm.parse(system, retry, CoachingPacket)
        usages.append(usage)
        problems = check_packet(packet, items)
        if problems:
            raise llm.LLMError("Packet failed checks twice: " + "; ".join(problems))

    return with_details(packet, items), usages


def with_details(packet, items=None):
    """Add what the app needs that Claude shouldn't decide: need area and source labels."""
    items = items or knowledge.rubric_items()
    item = items[packet.priority_rubric_item]
    data = packet.model_dump()
    data["english_gloss"] = readable_ids(data["english_gloss"], items)
    data["evidence"] = [readable_ids(line, items) for line in data["evidence"]]
    data["need_area"] = item["need_area"]
    data["sources"] = [knowledge.source_label(pid) for pid in packet.grounded_in]
    return data


# Synthetic demo visit (no real teacher or children): Grade 2 Marathi literacy lesson.
DEMO_VISIT = {
    "language": "mr",
    "grade": 2,
    "subject": "literacy",
    "rubric": {
        "home_language": "yes",
        "print_rich": "partly",
        "read_aloud_talk": "partly",
        "sounds_aksharas": "partly",
        "children_read": "no",
        "every_child_turn": "no",
        "pair_group_work": "no",
        "encouraging_feedback": "yes",
        "understanding_questions": "no",
    },
    "notes": [
        "Teacher read the textbook lesson aloud and the whole class repeated each line after her, three times. "
        "Only about five children in the front row were looking at the book.",
        "पाठ वाचताना मागच्या बाकावरची मुले फक्त ओठ हलवत होती, स्वतः वाचत नव्हती. कोणालाही एकट्याने वाचायला सांगितले नाही.",
        "Good start: she showed a big picture chart of a village market and children named everything in it "
        "very excitedly, some in their home words, and she praised every answer.",
    ],
}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    runs = 2 if "--twice" in sys.argv else 1
    for _ in range(runs):
        try:
            packet, usages = generate_packet(DEMO_VISIT)
        except llm.LLMError as err:
            sys.exit(f"Could not generate packet: {err}")
        print(json.dumps(packet, ensure_ascii=False, indent=2))
        for usage in usages:
            print(json.dumps(usage), file=sys.stderr)


if __name__ == "__main__":
    main()

# Feedback 1: Strengthening the quality of observations ✅ Implemented

> *"The product's success largely hinges on the quality of observations captured by mentors. You could consider
> introducing AI-generated probing questions, particularly to support new mentors."*

**Our approach:** ask *why* only where a practice fell short. Make the answer one tap. Then use that answer three
ways: to shape the teacher's feedback, to carry the follow-up into the next visit, and to give the block officer
support planning. The visit still works fully offline and adds no paperwork.
Background research: [`research/observation-quality-research.md`](research/observation-quality-research.md).

## What changed

| | What the mentor / teacher / officer gets | Where |
|---|---|---|
| **AI probing questions** | When the visit ends, every item rated *Partly* or *No* gets an optional "why?" with 2-3 prefilled answers that Claude writes for that item (e.g. "Why were the number cards not used?" → *No materials in class* / *Not enough time* / *Teacher not sure how*). The mentor taps one, types a short answer, or skips. | `services/review.py`, `pages/Observe.jsx` |
| **Low friction** | Each question is a one-line row. The first 2 start open; answering one closes it and opens the next; the rest wait behind "+ N more" until the mentor starts answering. A counter shows "2 of 5 answered". Answers show under the checklist item ("Why: …"). The "Nothing missed" message says the whys are optional. | `pages/Observe.jsx` |
| **Offline first** | No signal (or Claude unavailable): the same rows with a plain "Why was this rated Partly?" and 4 fixed one-tap reasons. Answers are saved on the phone and sync with the visit. | `lib/visits.js`, `lib/sync.js`, `visits.probes_json` |
| **Whys shape the feedback** | The answers are the mentor's diagnosis and the starting point of the coaching packet. The priority item's reason drives the practice, demo, action and next-visit check (no materials → stones and sticks; teacher unsure → smaller step plus a demo; large class → pairs; no time → fit it into the lesson). The evidence quotes it, and the mentor's summary lists the other reasons. Verified live: 5 of 5 whys asked and used. | `services/packet.py` |
| **Whys carry into follow-ups** | The next visit's card shows "Why it fell short last time: … Has that changed?" The coaching history shows the reason under each past focus, and the next packet builds on it. The whys also go into the visit report. | `controllers/history.py`, `followups.py`, `reports.py`, `pages/School.jsx` |
| **Gap drivers for the block** | When the packet is made, the same Claude call also sorts each weak item's reason into a short, reusable driver list (materials, time, class size, method unclear, absence/home language). A new driver is added only when none fits; names are de-duplicated and the list is capped at 10. | `controllers/drivers.py` |
| **Grouped by checklist area** | The block page shows "What's behind the gaps" by checklist area (the same need areas the checklist uses), and a "Main reason" under each need. Each teacher's latest visit counts, combined per school; only school counts are shown, and only when ≥2 schools share a reason. | `services/block.py`, `controllers/block.py`, `pages/Block.jsx` |

**Supporting new mentors:**
- The prefilled answers model what to look for and why a practice usually fails, so the questions teach a
  diagnostic habit.
- The "last time's reason" on the next-visit card lets a mentor who takes over a school pick up where the last
  one stopped.

**Also:**
- Text in English, Marathi and Hindi.
- Demo data seeds drivers, so the block page shows the story on first start.
- An eval case with whys.
- 5 backend tests (`backend/tests/test_drivers.py`).
- Plan: [`plans/probes-and-drivers.md`](plans/probes-and-drivers.md).

## Parked for later

- **Measurable observation format** (counts, quotes, observable actions; research #7). Needs practice-based
  guidance from mentors first, so we don't impose a format that slows them down.
- **School-level vs teacher-level counts.** A school counts once per reason, whether 1 or 4 of its teachers
  struggle with it, so depth within a school is hidden. This is deliberate for privacy. Option: show "3 schools,
  5 teachers" with a stricter threshold (e.g. teacher counts only at ≥5).
- **Admin screen to merge or rename drivers.** The guardrails keep the list small for now.
- **Per-area driver lists.** E.g. "materials" makes sense for maths but not for feedback; today one shared list is
  grouped by area.
- **Privacy threshold.** `MIN_SCHOOLS = 2` suits the 5-school demo; a real block (20-30 schools) should use 5.
- **2-3 child spot-check** and **calibration / co-observation** (research #4, #6): separate workflows.

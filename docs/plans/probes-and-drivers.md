# Plan: probing questions and gap drivers (side feature)

**Why:** Evaluator feedback asked for richer observations: *why* an item was rated poor or good, not only the
rating. See `docs/research/observation-quality-research.md`, implication #2 (just-in-time probes) and #3
(branching "why"). Measurable note formatting (#7) is deferred until we have practice-based guidance.

**Shape of the feature**

| Step | What happens | Where it runs |
|---|---|---|
| 1. Probe | A short "why?" for every item rated partly/no before the visit ends (optional, one tap each; first 2 open, the rest as dropdown rows); mentor taps or types an answer, or skips | Phone. Claude-written when online, a fixed question when offline |
| 2. Feedback | Probe answers go into the coaching packet prompt; the action is fitted to the reason | Server, existing packet call |
| 3. Drivers | The same packet call buckets each weak item's reason into a driver, reusing the existing driver list | Server, existing packet call |
| 4. Monitoring | Block officer sees which drivers are behind weak practices, counted by school | Block page |

The visit never needs signal. No extra Claude calls: probes ride on the existing "Before you end the visit"
check, and drivers ride on the existing packet call.

---

## 1. Probes on the phone

**Backend: `services/review.py`, `controllers/review.py`**
- Add `probes: list[Probe]` to `VisitReview`. `Probe = {item_id | null, question, quick_answers: list[str] (2-3)}`.
- Prompt: one probe per item rated partly/no, most useful first, in the mentor's language, aimed at
  1. items rated partly/no whose reason is not in the notes ("why?"),
  2. items rated yes with no supporting detail in the notes ("what did you see?").
- Drop probes whose `item_id` is not on the checklist (same filter as mismatches).

**Frontend: `pages/Observe.jsx` (`EndVisitReview`), `lib/visits.js`**
- New section "A few quick questions" in the sheet. Each probe: chips from `quick_answers`, plus a short text
  box. Every probe can be skipped.
- Offline fallback (no AI): for each partly/no item that the notes never mention (`• <item name>:` lines from
  `noteAbout`), show "Why partly/no? What did you see?" with a text box only.
- Save with `answerProbe(visitId, probe)`. Store answers in `visit.probes = [{item_id, question, answer, source: 'ai' | 'offline'}]`
  (Dexie: non-indexed field, no schema bump).
- Under a checklist item that has an answer, show one line: `Why: <answer>`.
- Strings in `lib/strings.js` (en/mr/hi): section title, offline question, skip, ~4 keys.

**Sync: `api/visits.js`, `controllers/visits.py`, `db.py`**
- `syncVisit` sends `probes`. `VisitIn.probes: list[ProbeIn] = []` (length limits on text).
- New column `visits.probes_json TEXT` via the existing `ADDED_COLUMNS` migration.
- `get_visit` returns `probes`.

## 2. Probe answers in the feedback

**`services/packet.py` (`visit_prompt`, `INSTRUCTIONS`)**
- New prompt block after the notes: `Mentor's answers to follow-up questions:` → `- <item wording> (<rating>): <question> → <answer>`.
- One instruction: "When the mentor gave a reason for a rating, fit the action to it. Missing materials → use
  local materials. Unsure of the method → a smaller step with a demo. Large or multi-grade class → pairs or
  groups. Never suggest what the answers show the teacher already does."
- `controllers/visits.py` `process_visit` passes `probes` into `generate_packet`.

**`pages/Packet.jsx`**
- In "Your notes, as the app heard them", list the questions and answers after the typed note. The mentor can
  see what the advice was based on.

## 3. Drivers, derived by Claude at sync

**Driver registry: `db.py`**
```sql
CREATE TABLE IF NOT EXISTS drivers (
    id TEXT PRIMARY KEY,          -- slug, e.g. 'materials_missing'
    label TEXT NOT NULL,          -- English label; seeded ones also have strings.js translations
    seeded INTEGER NOT NULL DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS visit_drivers (
    visit_id INTEGER NOT NULL REFERENCES visits(id),
    item_id TEXT NOT NULL,
    driver_id TEXT NOT NULL REFERENCES drivers(id),
    evidence TEXT,                -- the short phrase from notes/answers it was based on (mentor-only)
    PRIMARY KEY (visit_id, item_id)
);
```
Seed list (`seed.py`, `seeded = 1`): `materials_missing`, `time_pressure`, `large_or_multigrade`,
`method_unclear`, `children_absent_or_language`.

**Packet call: `services/packet.py`**
- Add to `CoachingPacket`:
  `drivers: list[DriverTag]`, where `DriverTag = {item_id, driver_id, new_driver_label | null, evidence}`.
  Mentor-only and never shown to the teacher (not in `TEACHER_FIELDS`).
- `visit_prompt` appends `Known drivers (reuse one of these ids):` followed by `- id: label` from the `drivers` table.
- Instruction: "For each item rated partly/no whose reason is clear from the notes or answers, pick the
  closest known driver. Propose a new one (`driver_id: "new"` + a 2-5 word `new_driver_label`) only if none fits
  at all. If the reason isn't stated, leave the item out; never guess." Drivers are derived from the notes even
  when no probe was answered.

**Guardrails against category sprawl: `controllers/visits.py` (`save_drivers`)**
1. The prompt lists the existing drivers, so Claude reuses them by default.
2. A proposed new driver is first matched against existing labels (case-insensitive slug). Only if there is no
   match is it inserted with `seeded = 0`.
3. Cap: if there are already `MAX_DRIVERS` (10) drivers, a new proposal is saved as `other` instead.
4. Block visibility: the existing `MIN_SCHOOLS` privacy rule hides one-off categories. A driver reaches the
   block page only once enough schools share it; below that it counts as "other reasons".
- On retry, `process_visit` deletes the visit's `visit_drivers` rows and rewrites them (idempotent).
- Drivers are tied to the packet run, so mentor edits to the packet text don't change them.

## 4. Drivers on the block page

**`services/block.py`, `controllers/block.py`**
- `aggregate_drivers(latest_drivers_by_school, labels, min_schools)`: count distinct schools per driver, using
  each school's latest *approved* visit (same basis as needs). Returns `{drivers: [{driver_id, label, schools}], other_schools}`.
- `block_summary()` adds `drivers` to its response. Only counts and labels go out, never notes, evidence or names.

**`pages/Block.jsx`**
- New card under the need areas: **"What's behind the gaps"**. Each row reads "Materials not available — 3 of
  5 schools", using the same bar component as the needs list. Seeded driver ids use `t('driver.<id>')`; Claude-added
  ones show their English label.
- One hint line: drivers suggest the kind of support (training vs supply vs staffing).

## 5. Demo data, checks, write-up

- `seed.py`: give a few history visits `visit_drivers` rows (e.g. `materials_missing` at 2 schools,
  `method_unclear` at 3), so `/block` shows the card on first start. Add a `probes_json` to one of Sunita's visits.
- `evals/cases.jsonl`: 1-2 cases with probe answers. The grader checks that the action fits the stated reason and
  that `drivers` reuse known ids.
- README: one line in sample input #1 ("answer a quick question in the end-of-visit sheet"), plus a row in the
  feature list.
- `docs/feedback-1-observation-quality.md`: short table mapping the feedback to what was built and what was
  deferred (measurable formatting, child spot-check, calibration).
- Checks: `npm run lint && npm run build`; backend pytest for `aggregate_drivers` and `save_drivers` (match,
  cap, retry).

## Order of work

1. DB columns and tables, `VisitIn.probes`, sync payload (plumbing; nothing visible yet)
2. Probes in `review.py` + the sheet UI + offline fallback
3. Packet prompt: probe answers + drivers output + `save_drivers`
4. Block aggregation + card; seed data
5. Packet page Q&A display, strings, README, eval cases, write-up

**Out of scope:** measurable note formatting, admin screen to merge or rename drivers, fixed per-item "why" chips,
probing after the visit has ended.

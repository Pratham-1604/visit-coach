# Feedback 3 & 4: Visit focus and contextualised observation questions ✅ Implemented

> **3.** *"Currently, the focus of the visit, whether it is a specific academic focus or a general visit, appears
> to be predefined. As a user, we were unable to identify how to edit or change this. The mentor should have the
> flexibility to select or modify the focus of the visit."*
>
> **4.** *"The observation questionnaire is fairly generic, with questions on competencies such as blending
> appearing irrespective of the selected focus area. We recommend introducing a rule-based mapping between the
> visit focus and the observation questions, so that selecting a particular focus triggers a relevant set of
> questions."*

**Our approach:**
- The mentor **chooses** a focus before every visit and can change it during the visit.
- Rule-based suggestions from the school and the teacher, side by side, explain what to pick and why.
- Each focus maps by rule to its checklist items, which come first; the rest of the checklist stays one tap away.

## Visit focuses

Each focus is a set of the checklist's **need areas**, so the mapping is a rule, not a hand-picked list. Every
need area belongs to exactly one focus.

| Focus | The mentor watches for | Need areas |
|---|---|---|
| General visit | The whole lesson (first visit, or no clear need) | all |
| Talk, stories and print | Children talk, predict, retell; print is used | Oral language |
| Reading and writing | Sounds and aksharas, reading on their own, own writing | Early reading, Writing |
| Early maths | Objects before symbols, everyday problems, explaining how | Concrete maths, Maths reasoning |
| Every child takes part | Back rows and slower learners get turns, home language, pairs/groups | Inclusion |
| Learning by doing | Active with materials and play | Active learning |
| Questions and feedback | Questions check understanding; feedback is specific and kind | Feedback |

Blending ("children break words into sounds and blend…") now only comes first in **Reading and writing**.

## What changed

| | Behaviour | Where |
|---|---|---|
| **Choose before starting** | **Start visit** opens "Visit focus for <teacher>". The focus is required, but picking one is a single tap. | `components/FocusPicker.jsx`, `pages/School.jsx` |
| **Suggested from three angles, with reasons** | **School priority**: the school's learning data, the same rule as the school badge (e.g. "46% of children at letter level or below"). **Most needed for this teacher**: teacher evidence only, from weak ratings in the last 3 visits and actions not done (e.g. "Rated Partly or No in 2 of the last 3 visits"). **Not looked at recently**: the longest gap since the focus was observed, shown after 4 weeks; on a first visit, "General visit". Suggestions that agree merge into one card. When school and teacher disagree, both are shown with their reasons and the mentor decides; nothing is pre-selected. | `services/visit_focus.py`, `controllers/schools.py`, `components/FocusPicker.jsx` |
| **School focus → school priority** | The old fixed badge ("Focus: literacy / numeracy / general", likely what the judges saw) is now **"School priority: reading / maths / every child takes part"**, with the note that the mentor chooses each visit's focus. Home filters: "Reading / Maths priority". "Focus" now always means the visit focus the mentor picks. | `lib/strings.js`, `pages/School.jsx`, `pages/Home.jsx` |
| **Change any time** | The visit screen shows "Visit focus: … · Change". | `pages/Observe.jsx` |
| **Focus decides the questions** | The focus's items come first. The rest fold under "Other items (optional) · N". Only focus items count as "not rated" when the visit ends. | `pages/Observe.jsx` |
| **Focus widens** | Rating an item outside the focus widens the visit to that item's whole focus. The header shows "Reading and writing + Early maths", the widened category moves up beside the chosen one, and a note explains why. Un-rating narrows it back. | `pages/Observe.jsx` |
| **Feedback respects the focus** | The coaching packet picks its one priority from the focus, or from areas it widened to, unless the notes show something clearly more urgent; it then says why. | `services/packet.py`, `controllers/visits.py` |
| **History** | Each visit stores its focus; the coaching history shows "Focus: …". | `visits.visit_focus`, `controllers/history.py` |
| **State checklist upload** | No new upload columns. Uploads already require a valid need area per item, so focuses map automatically, and a focus with no items in a state's checklist isn't offered. | `services/knowledge.py`, `controllers/checklists.py` |
| **Offline** | Suggestions are part of the offline pack (school data), so the picker works in school with no signal. | `controllers/offline.py` |

**Follow-ups stay independent.** Checking the last action is its own step on the school page, whatever the focus.
Follow-up results *feed* "most needed for this teacher": actions that keep not getting done mark a category the
teacher struggles with.

**Also:**
- Text in English, Marathi and Hindi.
- Demo history visits carry a focus.
- 5 rule tests (`backend/tests/test_visit_focus.py`).

## Parked for later

- **Weights vs a fixed rule order.** "Most needed" uses 0.6 × weak ratings + 0.4 × follow-ups (a first guess, in
  `services/visit_focus.py`; school data is its own suggestion, so it isn't counted twice). A fixed order, such as
  follow-ups first, would be easier to explain but ignores smaller signals.
- **CRP-set school priority.** Let the CRP say "this school needs X", with the data-based priority as the default.
  Open questions: who can set it, and when it expires.
- **Gap drivers in the score.** E.g. raise a focus where the reason was "teacher unsure how" (coachable), but not
  one where it was "no materials" (a supply problem).
- **Learned "not recent" threshold.** 4 weeks for now; later learn it per mentor from their visit gaps, e.g. flag
  gaps beyond mean + 2 standard deviations.
- **Time available per visit.** E.g. suggest General only when the mentor has a whole lesson. Research: about 40
  minutes of observation in UP's 2-hour visit; Teach uses two 15-minute segments.
- **Visits that never happened.** There's no visit schedule, so a missed visit can't be detected; this needs a
  visit-planning feature.
- **State-defined focuses or need areas.** All states currently share one set.
- **Focuses the checklist doesn't cover yet:** children who are behind / grouping by level (KPALP's "apragat"
  classes, TaRL), and Grade 1 school readiness (Vidya Pravesh).

## Sources

- **KPALP KP Academic Skill Matrix** (CETE, TISS 2023): "Has a well-defined plan for classroom visits with a focus"
  is expert (Level 3) Kendra Pramukh behaviour.
- **KV FLN monitoring tool:** literacy is split into Oral / Reading / Writing, which is why oral language is its own
  focus; visits are framed as follow-ups of the previous visit.
- **NIPUN Bharat guidelines §9.12:** the CRC's long list of duties, so focus matters.
- Kraft et al. coaching meta-analysis: focus matters more than dosage. See `research/observation-quality-research.md`.

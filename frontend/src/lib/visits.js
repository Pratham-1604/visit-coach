import { approveVisit, savePacket } from '../api/visits.js'
import { db, newId, now } from './db.js'
import { getSession } from './session.js'

// All visit changes go through these functions, so every write is saved to IndexedDB at once.

export async function startVisit(school, teacher, checklist, visitFocus) {
  const id = newId()
  await db.visits.add({
    id,
    school_id: school.id,
    teacher_id: teacher.id,
    school_name: school.name,
    teacher_name: teacher.name,
    grade: teacher.grade,
    language: school.language,
    subject: 'both', // the whole checklist in one list
    visit_focus: visitFocus, // chosen before the visit starts (rubric.visit_focuses); can be changed during it
    rubric: {},
    typed_note: '',
    probes: [], // answers to end-of-visit "why?" questions: [{item_id, question, answer, source}]
    mentor_name: getSession()?.user.name ?? '', // the server also sets it from the login
    children_present: null,
    grades_together: [teacher.grade],
    checklist_id: checklist.id, // the state checklist version in use when the visit started
    rubric_version: checklist.version,
    status: 'draft',
    started_at: now(),
    ended_at: null,
    updated_at: now(),
  })
  return id
}

export function setVisitFocus(visitId, visitFocus) {
  return updateVisit(visitId, { visit_focus: visitFocus })
}

export function updateVisit(visitId, changes) {
  return db.visits.update(visitId, { ...changes, updated_at: now() })
}

// Tapping the rating that is already chosen clears it (= skipped).
export async function rateItem(visitId, itemId, rating) {
  const visit = await db.visits.get(visitId)
  const rubric = { ...visit.rubric }
  if (rubric[itemId] === rating) delete rubric[itemId]
  else rubric[itemId] = rating
  return updateVisit(visitId, { rubric })
}

// The mentor's answer to an end-of-visit "why?" question: one per checklist item, a new answer replaces the
// old one, and an empty answer removes it. Synced with the visit; the server buckets it into a gap driver.
export async function answerProbe(visitId, { item_id, question, answer, source }) {
  const visit = await db.visits.get(visitId)
  const probes = (visit.probes ?? []).filter((probe) => probe.item_id !== item_id)
  if (answer.trim()) probes.push({ item_id, question, answer: answer.trim(), source })
  return updateVisit(visitId, { probes })
}

export function addNote(visitId, audio, mime, durationSeconds) {
  return db.notes.add({
    id: newId(),
    visit_id: visitId,
    audio,
    mime,
    duration_s: durationSeconds,
    created_at: now(),
  })
}

export function deleteNote(noteId) {
  return db.notes.delete(noteId)
}

// Keep only ratings for items shown in the visit, then mark the visit ready to sync.
export async function endVisit(visit, visibleItemIds) {
  const rubric = Object.fromEntries(
    Object.entries(visit.rubric).filter(([itemId]) => visibleItemIds.includes(itemId)),
  )
  // Read the answers from the phone, not the screen's copy: one typed just before "End visit" may not be on it yet.
  const saved = await db.visits.get(visit.id)
  const probes = (saved.probes ?? []).filter((probe) => rubric[probe.item_id])
  return updateVisit(visit.id, { rubric, probes, status: 'ready', ended_at: now() })
}

export function reopenVisit(visitId) {
  return updateVisit(visitId, { status: 'draft', ended_at: null })
}

// Send the mentor's packet edits (if any), approve, and remember the result on the phone.
export async function approvePacket(visit, edits) {
  if (edits) await savePacket(visit.server_id, edits)
  const server = await approveVisit(visit.server_id)
  await db.cache.put({ key: `/api/visits/${visit.server_id}`, value: server, saved_at: now() })
  await updateVisit(visit.id, { server_status: server.status, packet_draft: null })
  return server
}

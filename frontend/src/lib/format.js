// Dates as Indians write them: 25/10/2026.
export function formatDate(value) {
  if (!value) return ''
  // The server stores "2026-10-25 09:30:00" (UTC) without a zone; read it as UTC.
  const text = /^\d{4}-\d{2}-\d{2} \d/.test(value) ? `${value.replace(' ', 'T')}Z` : value
  return new Date(text).toLocaleDateString('en-IN')
}

// A checklist item's wording in the given language (rubric.json has en, hi, mr, ta).
export function itemText(item, language) {
  return item.text[language] ?? item.text.en
}

// True if a visit of this subject rates the item. New visits are 'both': the whole checklist in one list.
export function covers(subject, item) {
  return subject === 'both' || item.subject === 'both' || item.subject === subject
}

// Why to watch a school, in the mentor's language. Same rules as backend/app/services/focus.py.
export function focusReason(t, school) {
  const { area } = school.focus
  const pct = area === 'literacy' ? school.pct_reading_beginner : school.pct_numeracy_beginner
  return t(`focus.reason.${area}`, { pct })
}

// Same rule as the server (backend/app/services/packet.py CRP_NOTE): a note meant for the mentor.
const CRP_NOTE = /\[\s*(CRP|mentor)\b|\bCRP\s*:/i

export function hasCrpNote(text) {
  return CRP_NOTE.test(text ?? '')
}

// A gap driver's name: seeded drivers are translated (driver.<id>); ones Claude added later keep their English label.
export function driverLabel(t, driver) {
  const key = `driver.${driver.driver_id}`
  const translated = t(key)
  return translated === key ? driver.label : translated
}

// The visit focus a visit uses (older drafts without one: general), and the need areas it covers.
export function visitFocus(rubric, visit) {
  const focuses = rubric.visit_focuses ?? []
  return focuses.find((focus) => focus.id === visit.visit_focus) ?? focuses.find((focus) => focus.id === 'general')
}

// True if an item belongs to the focus. A general visit (no need areas) covers every item.
export function inFocus(focus, item) {
  return !focus?.need_areas.length || focus.need_areas.includes(item.need_area)
}

import { useT } from '../lib/i18n.js'

// Choose what to look at in this visit. With a suggestion (school page): the school's priority, what is most
// needed for this teacher, and what hasn't been looked at recently, each with its reason; then every focus.
// Suggestions that agree are merged into one card; when they disagree, the mentor sees why and decides.
// Without a suggestion (changing focus during a visit): just the list.
// A focus is only offered if the state checklist has items for it (rubric.visit_focuses).
export default function FocusPicker({ focuses, suggestion, current, title, onPick, onClose }) {
  const t = useT()
  const offered = new Set(focuses.map((focus) => focus.id))
  const suggested = [
    suggestion?.school_priority && { kind: 'school_priority', ...suggestion.school_priority },
    suggestion?.most_needed && { kind: 'most_needed', ...suggestion.most_needed },
    suggestion?.not_recent && { kind: 'not_recent', ...suggestion.not_recent },
  ].filter((pick) => pick && offered.has(pick.focus))
  // Same focus from both angles: show it once, with both reasons.
  const cards = suggested.reduce((list, pick) => {
    const same = list.find((card) => card.focus === pick.focus)
    if (same) same.reasons.push(pick)
    else list.push({ focus: pick.focus, reasons: [pick] })
    return list
  }, [])
  // Specific focuses first, the general visit last.
  const ordered = [...focuses.filter((focus) => focus.id !== 'general'), ...focuses.filter((focus) => focus.id === 'general')]

  return (
    <div className="fixed inset-0 z-40">
      <button aria-label={t('focus_pick.close')} onClick={onClose} className="absolute inset-0 bg-slate-950/40" />
      <div className="absolute inset-x-0 bottom-0 mx-auto max-h-[85vh] max-w-xl space-y-4 overflow-y-auto rounded-t-2xl bg-white p-5 shadow-2xl md:bottom-auto md:top-16 md:rounded-2xl">
        <div>
          <h2 className="text-lg font-semibold">{title ?? t('focus_pick.title')}</h2>
          <p className="text-sm text-slate-500">{t('focus_pick.subtitle')}</p>
        </div>

        {cards.length > 0 && (
          <section className="space-y-2">
            {cards.map((card) => (
              <button
                key={card.focus}
                onClick={() => onPick(card.focus)}
                className="w-full rounded-xl border-2 border-emerald-600 bg-emerald-50 p-3 text-left"
              >
                <p className="text-xs font-semibold uppercase tracking-wide text-emerald-800">
                  {card.reasons.map((pick) => t(`focus_pick.${pick.kind}`)).join(' · ')}
                </p>
                <p className="mt-0.5 font-semibold text-slate-900">{t(`visit_focus.${card.focus}`)}</p>
                {card.reasons.map((pick) => (
                  <p key={pick.kind} className="text-sm text-slate-700">
                    {t(`focus_reason.${pick.reason}`, pick.params)}
                  </p>
                ))}
              </button>
            ))}
          </section>
        )}

        <section className="space-y-2">
          {cards.length > 0 && <h3 className="text-sm font-semibold text-slate-600">{t('focus_pick.other')}</h3>}
          <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200">
            {ordered.map((focus) => (
              <li key={focus.id}>
                <button
                  onClick={() => onPick(focus.id)}
                  aria-pressed={current === focus.id}
                  className={`w-full px-3 py-2.5 text-left ${current === focus.id ? 'bg-emerald-50' : ''}`}
                >
                  <span className="font-medium">
                    {t(`visit_focus.${focus.id}`)}
                    {current === focus.id && <span className="ml-2 text-xs text-emerald-700">✓ {t('focus_pick.current')}</span>}
                  </span>
                  <span className="block text-sm text-slate-500">{t(`visit_focus.${focus.id}.about`)}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>

        <div className="flex justify-end">
          <button onClick={onClose} className="rounded-lg border border-slate-300 px-4 py-2 font-medium text-slate-700">
            {t('focus_pick.close')}
          </button>
        </div>
      </div>
    </div>
  )
}

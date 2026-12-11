import { memo } from 'react'
import { formatDateTime, formatDuration, formatMiles } from '../../lib/format'

export const STOP_KINDS = {
  rest: { label: 'Rest', glyph: 'Z', color: '#4338ca' },
  break: { label: 'Break', glyph: '⏸', color: '#0e7490' },
  fuel: { label: 'Fuel', glyph: '⛽', color: '#b45309' },
}

/** Table of planned rest/fuel stops for the selected route (renders nothing when none were requested). */
function StopsList({ route }) {
  if (!route?.stops?.length) return null
  return (
    <section className="card p-4" aria-label="Planned rest and fuel stops">
      <h3 className="font-semibold text-ink">Planned stops</h3>
      <p className="mt-0.5 text-xs text-slate-500">Simplified US hours-of-service simulation; ETAs and weather include these stops.</p>
      <ul className="mt-3 divide-y divide-slate-100 text-sm">
        {route.stops.map((s, i) => {
          const info = STOP_KINDS[s.kind] ?? STOP_KINDS.break
          return (
            <li key={i} className="flex items-start gap-3 py-2">
              <span aria-hidden className="stop-pin shrink-0" style={{ background: info.color }}>{info.glyph}</span>
              <div className="min-w-0">
                <p className="font-medium text-slate-800">{info.label} · {formatDuration(s.duration_minutes)} <span className="font-normal text-slate-500">at {formatMiles(s.distance_miles)}</span></p>
                <p className="text-xs text-slate-500">{formatDateTime(s.arrive)} → {formatDateTime(s.depart)} · {s.reason}</p>
              </div>
            </li>
          )
        })}
      </ul>
    </section>
  )
}

export default memo(StopsList)

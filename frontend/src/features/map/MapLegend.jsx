import { RISK, RISK_LEVELS, UNKNOWN_RISK } from '../../lib/risk'

export default function MapLegend() {
  return (
    <div className="card absolute right-3 top-24 z-10 hidden p-2.5 text-xs sm:block" aria-label="Checkpoint risk legend">
      <p className="mb-1 font-semibold text-slate-700">Checkpoint risk</p>
      <ul className="space-y-1">
        {[...RISK_LEVELS.map((k) => RISK[k]), UNKNOWN_RISK].map((r) => (
          <li key={r.key} className="flex items-center gap-1.5 text-slate-600"><span aria-hidden className="h-2.5 w-2.5 rounded-full border border-white shadow" style={{ background: r.color }} />{r.label}</li>
        ))}
      </ul>
    </div>
  )
}

/** Same key as a wrapping strip under the map, for phones where the floating legend would cover the map. */
export function RiskKeyStrip() {
  return (
    <ul className="flex flex-wrap gap-x-3 gap-y-1 border-t border-slate-100 px-3 py-2 text-xs text-slate-600 sm:hidden" aria-label="Checkpoint risk key">
      {[...RISK_LEVELS.map((k) => RISK[k]), UNKNOWN_RISK].map((r) => (
        <li key={r.key} className="flex items-center gap-1.5"><span aria-hidden className="h-2.5 w-2.5 rounded-full" style={{ background: r.color }} />{r.label}</li>
      ))}
    </ul>
  )
}

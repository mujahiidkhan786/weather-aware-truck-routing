import { memo } from 'react'
import { Award, Clock, OctagonAlert, Ruler } from 'lucide-react'
import { formatAverageRisk, riskInfo, routeColor } from '../../lib/risk'
import { formatDateTime, formatDuration, formatMiles } from '../../lib/format'

function Stat({ label, value, color }) {
  return (
    <div>
      <dt className="text-[11px] font-medium uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="text-sm font-semibold" style={color ? { color } : undefined}>{value}</dd>
    </div>
  )
}

function RouteCard({ route, selected, onSelect }) {
  const miles = route.risk_miles
  return (
    <button
      type="button"
      onClick={() => onSelect(route.id)}
      aria-pressed={selected}
      className={`card press w-full p-4 text-left focus-visible:outline-2 ${selected ? 'ring-2 ring-offset-2 ring-offset-surface' : 'hover:-translate-y-0.5 hover:border-slate-300 hover:shadow-md'}`}
      style={selected ? { '--tw-ring-color': routeColor(route.index) } : undefined}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex items-center gap-2">
          <span aria-hidden className="h-3 w-8 rounded-full" style={{ background: routeColor(route.index) }} />
          <h3 className="font-semibold text-ink">{route.name}</h3>
        </div>
        {route.is_recommended && (
          <span className="inline-flex items-center gap-1 rounded-full bg-teal-700 px-2 py-0.5 text-xs font-semibold text-on-brand">
            <Award aria-hidden className="h-3 w-3" /> Recommended
          </span>
        )}
      </div>

      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2.5">
        <Stat label="Distance" value={<span className="inline-flex items-center gap-1"><Ruler aria-hidden className="h-3.5 w-3.5 text-slate-400" />{formatMiles(route.distance_miles)}</span>} />
        <Stat label={route.stop_minutes > 0 ? 'Total time (with stops)' : 'Travel time'} value={<span className="inline-flex items-center gap-1"><Clock aria-hidden className="h-3.5 w-3.5 text-slate-400" />{formatDuration(route.duration_minutes)}</span>} />
        {route.stop_minutes > 0 && <div className="col-span-2"><Stat label={`Driving ${formatDuration(route.duration_minutes - route.stop_minutes)} · ${route.stops.length} stop${route.stops.length === 1 ? '' : 's'}`} value={`${formatDuration(route.stop_minutes)} stopped`} /></div>}
        <div className="col-span-2"><Stat label="Estimated arrival" value={formatDateTime(route.arrival_time)} /></div>
        <Stat label="Severe miles" value={formatMiles(miles.severe)} color={miles.severe > 0 ? riskInfo('severe').color : undefined} />
        <Stat label="High-risk miles" value={formatMiles(miles.high)} color={miles.high > 0 ? riskInfo('high').color : undefined} />
        <div className="col-span-2"><Stat label="Average risk" value={formatAverageRisk(route.average_risk)} /></div>
      </dl>

      {route.has_no_travel && (
        <p className="mt-3 flex items-start gap-1.5 rounded-lg bg-purple-50 px-2.5 py-2 text-xs font-semibold text-purple-900">
          <OctagonAlert aria-hidden className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          No Travel conditions on {formatMiles(miles.no_travel)} of this route
        </p>
      )}
    </button>
  )
}

export default memo(RouteCard)

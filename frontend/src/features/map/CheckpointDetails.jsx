import { X } from 'lucide-react'
import RiskBadge from '../../components/ui/RiskBadge'
import { formatDateTime, formatMiles, formatNumber } from '../../lib/format'

function Row({ label, value, badge }) {
  return (
    <div className="flex items-center justify-between gap-3 py-1">
      <dt className="text-slate-500">{label}</dt>
      <dd className="flex items-center gap-2 font-medium text-slate-900">{value}{badge}</dd>
    </div>
  )
}

export default function CheckpointDetails({ checkpoint, onClose }) {
  if (!checkpoint) return null
  const w = checkpoint.weather
  const title = checkpoint.is_origin ? 'Origin' : checkpoint.is_destination ? 'Destination' : `Checkpoint ${checkpoint.sequence}`
  return (
    <aside aria-label="Checkpoint details" className="card absolute bottom-3 left-3 z-10 max-h-[calc(100%-1.5rem)] w-[min(20rem,calc(100%-1.5rem))] overflow-y-auto p-3 text-sm shadow-lg">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h3 className="font-semibold text-ink">{title}</h3>
          <p className="text-xs text-slate-500">{formatMiles(checkpoint.distance_miles)} from origin · ETA {formatDateTime(checkpoint.eta)}</p>
        </div>
        <button type="button" onClick={onClose} aria-label="Close checkpoint details" className="press -mr-1 -mt-1 shrink-0 rounded-md p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-800"><X aria-hidden className="h-4 w-4" /></button>
      </div>
      {w.available ? (
        <dl className="mt-2 divide-y divide-slate-100">
          <Row label="Wind speed" value={w.wind_mph == null ? 'n/a' : `${formatNumber(w.wind_mph)} mph`} badge={<RiskBadge risk={checkpoint.wind_risk} />} />
          <Row label="Rainfall" value={w.rain_in_per_hr == null ? 'n/a' : `${formatNumber(w.rain_in_per_hr, 2)} in/hr`} badge={<RiskBadge risk={checkpoint.rain_risk} />} />
          <Row label="Snowfall" value={w.snow_in_per_hr == null ? 'n/a' : `${formatNumber(w.snow_in_per_hr, 2)} in/hr`} badge={<RiskBadge risk={checkpoint.snow_risk} />} />
          <Row label="Overall (load-adjusted)" value="" badge={<RiskBadge risk={checkpoint.overall_risk} />} />
        </dl>
      ) : (
        <p className="mt-2 rounded-lg bg-slate-50 p-2 text-slate-600">{w.note || 'No forecast data for this checkpoint.'}</p>
      )}
      {checkpoint.load_rule && <p className="mt-2 rounded-lg bg-purple-50 p-2 text-xs font-medium text-purple-900">Load rule applied: {checkpoint.load_rule}</p>}
      {w.available && w.forecast_time && <p className="mt-2 text-[11px] text-slate-400">Forecast hour: {formatDateTime(w.forecast_time)}</p>}
    </aside>
  )
}

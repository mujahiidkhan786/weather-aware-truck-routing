import { memo, useMemo } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { RISK, RISK_LEVELS, UNKNOWN_RISK, formatAverageRisk, riskInfo } from '../../lib/risk'
import { formatDateTime, formatDuration, formatMiles } from '../../lib/format'
import { useChartColors } from '../../lib/theme'

const MILE_KEYS = { low: 'low', moderate: 'moderate', high: 'high', severe: 'severe', no_travel: 'no_travel' }

function RiskBreakdown({ route, interval }) {
  const miles = route.risk_miles
  const total = route.distance_miles || 1
  const c = useChartColors()
  const timeline = useMemo(
    () => route.checkpoints.map((c) => ({
      mile: Math.round(c.distance_miles),
      level: riskInfo(c.overall_risk).value ?? 0,
      risk: c.overall_risk,
    })),
    [route.checkpoints],
  )

  return (
    <div className="space-y-5">
      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          ['Distance', formatMiles(route.distance_miles)],
          ['Travel time', formatDuration(route.duration_minutes)],
          ['Arrival', formatDateTime(route.arrival_time)],
          ['Average risk', formatAverageRisk(route.average_risk)],
        ].map(([k, v]) => (
          <div key={k} className="rounded-xl bg-slate-50 px-3 py-2">
            <dt className="text-[11px] font-medium uppercase tracking-wide text-slate-500">{k}</dt>
            <dd className="text-sm font-semibold text-ink">{v}</dd>
          </div>
        ))}
      </dl>

      <div>
        <h4 className="mb-2 text-sm font-semibold text-ink">Risk miles</h4>
        <div className="flex h-4 w-full overflow-hidden rounded-full bg-slate-100" role="img" aria-label="Share of route miles by risk level">
          {RISK_LEVELS.map((k) => miles[MILE_KEYS[k]] > 0 && (
            <div key={k} style={{ width: `${(miles[k] / total) * 100}%`, background: RISK[k].color }} title={`${RISK[k].label}: ${formatMiles(miles[k])}`} />
          ))}
          {miles.unknown > 0 && <div style={{ width: `${(miles.unknown / total) * 100}%`, background: UNKNOWN_RISK.color }} title="No forecast data" />}
        </div>
        <ul className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1.5 text-sm sm:grid-cols-3">
          {RISK_LEVELS.map((k) => (
            <li key={k} className="flex items-center justify-between gap-2">
              <span className="flex items-center gap-1.5 text-slate-600"><span aria-hidden className="h-2.5 w-2.5 rounded-full" style={{ background: RISK[k].color }} />{RISK[k].label}</span>
              <span className="font-semibold tabular-nums text-slate-800">{formatMiles(miles[k])}</span>
            </li>
          ))}
          {miles.unknown > 0 && (
            <li className="flex items-center justify-between gap-2">
              <span className="flex items-center gap-1.5 text-slate-600"><span aria-hidden className="h-2.5 w-2.5 rounded-full" style={{ background: UNKNOWN_RISK.color }} />No data</span>
              <span className="font-semibold tabular-nums">{formatMiles(miles.unknown)}</span>
            </li>
          )}
        </ul>
        <p className="mt-2 text-xs text-slate-500">
          Each checkpoint (every {interval} mi) represents the stretch of road nearest to it; No Travel miles are reported separately from Severe miles.
        </p>
      </div>

      <div>
        <h4 className="mb-2 text-sm font-semibold text-ink">Load-adjusted risk along the route</h4>
        <div className="h-40" role="img" aria-label="Checkpoint risk level by distance from origin">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={timeline} margin={{ top: 4, right: 8, bottom: 0, left: -20 }} barCategoryGap={1}>
              <CartesianGrid vertical={false} stroke={c.grid} />
              <XAxis dataKey="mile" tick={{ fontSize: 11, fill: c.tick }} stroke={c.grid} unit=" mi" interval="preserveStartEnd" minTickGap={24} />
              <YAxis domain={[0, 5]} ticks={[1, 2, 3, 4, 5]} tick={{ fontSize: 11, fill: c.tick }} stroke={c.grid} />
              <Tooltip
                cursor={{ fill: c.cursor }}
                contentStyle={c.tooltip}
                formatter={(_, __, p) => [riskInfo(p.payload.risk).label, 'Risk']}
                labelFormatter={(m) => `Mile ${m}`}
              />
              <Bar dataKey="level" isAnimationActive={false}>
                {timeline.map((d, i) => <Cell key={i} fill={riskInfo(d.risk).color} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
        <p className="text-xs text-slate-500">1 = Low · 2 = Moderate · 3 = High · 4 = Severe · 5 = No Travel · 0 = no forecast data</p>
      </div>
    </div>
  )
}

export default memo(RiskBreakdown)

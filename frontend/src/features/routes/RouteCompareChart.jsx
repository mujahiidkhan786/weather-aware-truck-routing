import { memo, useMemo } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { RISK, RISK_LEVELS } from '../../lib/risk'
import { useChartColors } from '../../lib/theme'

function RouteCompareChart({ routes }) {
  const c = useChartColors()
  const data = useMemo(() => routes.map((r) => ({ name: r.name, ...r.risk_miles })), [routes])
  return (
    <div>
      <h3 className="mb-2 text-sm font-semibold text-ink">Risk miles by route</h3>
      <div className="h-56" role="img" aria-label="Stacked bar chart comparing risk miles of each route">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 4, right: 8, bottom: 0, left: -12 }}>
            <CartesianGrid vertical={false} stroke={c.grid} />
            <XAxis dataKey="name" tick={{ fontSize: 12, fill: c.tick }} stroke={c.grid} />
            <YAxis tick={{ fontSize: 11, fill: c.tick }} stroke={c.grid} unit=" mi" />
            <Tooltip cursor={{ fill: c.cursor }} contentStyle={c.tooltip} formatter={(v, n) => [`${Number(v).toFixed(1)} mi`, RISK[n]?.label ?? n]} />
            <Legend formatter={(v) => RISK[v]?.label ?? 'No data'} wrapperStyle={{ fontSize: 12, color: c.tick }} />
            {RISK_LEVELS.map((k) => <Bar key={k} dataKey={k} stackId="r" fill={RISK[k].color} isAnimationActive={false} />)}
            <Bar dataKey="unknown" stackId="r" fill="#94a3b8" isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}
export default memo(RouteCompareChart)

import { WEATHER_LAYERS } from '../../lib/weatherLayers'

export default function RiskLegend({ layer }) {
  const cfg = WEATHER_LAYERS[layer]
  const fmt = (v, i) => `${i === cfg.thresholds.length - 1 ? '≥ ' : ''}${v.toFixed(cfg.decimals === 0 ? 0 : cfg.decimals)}`
  return (
    <div aria-label={`${cfg.label} heatmap legend`}>
      <div className="flex items-baseline justify-between text-xs">
        <span className="font-semibold text-slate-700">{cfg.label} intensity</span>
        <span className="text-slate-500">{cfg.unit}</span>
      </div>
      <div className="mt-1 h-2.5 rounded-full" style={{ background: `linear-gradient(to right, ${cfg.ramp.join(',')})` }} />
      <div className="mt-1 flex justify-between text-[11px] tabular-nums text-slate-500">
        {cfg.thresholds.map((t, i) => <span key={t}>{fmt(t, i)}</span>)}
      </div>
      <p className="mt-1.5 text-[11px] leading-snug text-slate-500">
        Ticks sit on the Low / Moderate / High / Severe / No Travel boundaries. Colour is smoothed between real forecast sample points
        (dots, zoom in) for display only — smoothed colour between dots is not a forecast value.
      </p>
    </div>
  )
}

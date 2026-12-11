import { Pause, Play } from 'lucide-react'
import { useEffect, useState } from 'react'
import { formatDateTime } from '../../lib/format'

export default function ForecastSlider({ hour, onChange, maxHour, departure }) {
  const [playing, setPlaying] = useState(false)

  useEffect(() => {
    if (!playing) return undefined
    const t = setInterval(() => onChange((h) => (h >= maxHour ? 0 : h + 1)), 700)
    return () => clearInterval(t)
  }, [playing, maxHour, onChange])

  const max = Math.max(0, maxHour)
  const ticks = max >= 4 ? [0, 0.25, 0.5, 0.75, 1].map((f) => Math.round(max * f)) : [0, max]
  const when = new Date(new Date(departure).getTime() + hour * 3600_000).toISOString()
  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
        <label htmlFor="forecast-hour" className="text-sm font-semibold text-ink">Forecast time</label>
        <span className="rounded-full bg-navy-900 px-2.5 py-1 text-xs font-semibold tabular-nums text-on-brand dark:bg-teal-50 dark:text-teal-900" aria-live="polite">
          {hour === 0 ? 'Departure' : `+${hour} h`} · {formatDateTime(when)}
        </span>
      </div>
      <div className="mt-2 flex items-center gap-3">
        <button type="button" onClick={() => setPlaying((p) => !p)} aria-label={playing ? 'Pause forecast animation' : 'Play forecast animation'} disabled={max === 0} className={`press flex h-10 w-10 shrink-0 items-center justify-center rounded-full border disabled:opacity-40 ${playing ? 'border-teal-brand bg-teal-50 text-teal-900' : 'border-slate-200 text-ink hover:border-teal-brand hover:text-teal-brand'}`}>
          {playing ? <Pause aria-hidden className="h-4 w-4" /> : <Play aria-hidden className="h-4 w-4" />}
        </button>
        <input id="forecast-hour" type="range" min={0} max={max} step={1} value={Math.min(hour, max)} disabled={max === 0} onChange={(e) => onChange(Number(e.target.value))} className="h-6 w-full min-w-0 cursor-pointer touch-pan-y accent-teal-700" aria-valuetext={`${hour} hours after departure`} />
      </div>
      <div aria-hidden className="mt-1 flex justify-between pl-[3.25rem] text-[11px] tabular-nums text-slate-500">
        {ticks.map((t, i) => <span key={i}>{t} h</span>)}
      </div>
    </div>
  )
}

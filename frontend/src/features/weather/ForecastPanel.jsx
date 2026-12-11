import { useEffect } from 'react'
import { CloudRain, Eye, EyeOff, Snowflake, Wind } from 'lucide-react'
import Alert from '../../components/ui/Alert'
import Spinner from '../../components/ui/Spinner'
import { LAYER_KEYS, WEATHER_LAYERS, lastAvailableHour } from '../../lib/weatherLayers'
import ForecastSlider from './ForecastSlider'
import RiskLegend from './RiskLegend'

const ICONS = { rain: CloudRain, wind: Wind, snow: Snowflake }

export default function ForecastPanel({ forecastQuery, layer, onLayerChange, hour, onHourChange, visible, onToggleVisible, departure }) {
  const { data, isLoading, isError, error } = forecastQuery
  const maxHour = data ? Math.min(data.hours, lastAvailableHour(data)) : 0
  const limited = data && maxHour >= 0 && maxHour < data.hours

  // Another route can have a shorter forecast window: keep the slider value inside it.
  useEffect(() => {
    if (data && hour > Math.max(0, maxHour)) onHourChange(Math.max(0, maxHour))
  }, [data, hour, maxHour, onHourChange])

  return (
    <section aria-labelledby="forecast-heading" className="card space-y-4 p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="forecast-heading" className="text-base font-semibold text-ink">Weather forecast · trip corridor</h2>
        <button type="button" onClick={onToggleVisible} className={`press inline-flex h-8 items-center gap-1.5 rounded-lg border px-2.5 text-xs font-medium ${visible ? 'border-teal-brand bg-teal-50 text-teal-900' : 'border-slate-200 text-slate-600 hover:border-slate-300 hover:bg-slate-50'}`} aria-pressed={visible}>
          {visible ? <Eye aria-hidden className="h-3.5 w-3.5" /> : <EyeOff aria-hidden className="h-3.5 w-3.5" />} Heatmap {visible ? 'on' : 'off'}
        </button>
      </div>

      <div role="radiogroup" aria-label="Weather layer" className="grid grid-cols-3 gap-2">
        {LAYER_KEYS.map((k) => {
          const Icon = ICONS[k]
          const active = layer === k
          return (
            <button key={k} type="button" role="radio" aria-checked={active} onClick={() => onLayerChange(k)} className={`press flex h-11 min-w-0 items-center justify-center gap-1.5 rounded-lg border px-2 text-sm font-medium ${active ? 'border-teal-brand bg-teal-50 font-semibold text-teal-900 shadow-sm' : 'border-slate-200 text-slate-600 hover:border-slate-300 hover:bg-slate-50 hover:text-slate-800'}`}>
              <Icon aria-hidden className="h-4 w-4 shrink-0" /> <span className="truncate">{WEATHER_LAYERS[k].label}</span>
            </button>
          )
        })}
      </div>

      {isLoading && <p className="flex items-center gap-2 text-sm text-slate-600"><Spinner /> Loading corridor forecast…</p>}
      {isError && <Alert tone="error" title="Forecast unavailable">{error?.response?.data?.error?.message || 'Could not load the corridor forecast.'}</Alert>}
      {data && (
        <>
          {maxHour >= 0 && <ForecastSlider hour={hour} onChange={onHourChange} maxHour={maxHour} departure={departure} />}
          {limited && <Alert tone="warning">Forecast data is only available for the first {maxHour} h after departure; later hours are not shown rather than estimated.</Alert>}
          {maxHour < 0 && <Alert tone="warning">No forecast data is available for this departure time.</Alert>}
          {data.failed_locations > 0 && <Alert tone="warning">{data.failed_locations} sample location(s) had no forecast and are omitted from the heatmap.</Alert>}
        </>
      )}
      <RiskLegend layer={layer} />
    </section>
  )
}

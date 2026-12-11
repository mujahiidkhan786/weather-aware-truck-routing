import { memo, useState } from 'react'
import { ArrowDownUp, CalendarDays, Clock, Gauge, Route as RouteIcon, Truck, Weight } from 'lucide-react'
import Spinner from '../../components/ui/Spinner'
import { localTimeZoneName } from '../../lib/format'
import LocationInput from './LocationInput'
import { CHECKPOINT_INTERVALS, VEHICLE_MODES, buildPayload, defaultDeparture, validateRouteForm } from './validation'

const EMPTY = { label: '' }

function RouteForm({ onSubmit, isLoading }) {
  const [values, setValues] = useState(() => ({
    origin: EMPTY, destination: EMPTY, ...defaultDeparture(), loadWeight: '42000', interval: 10, vehicleMode: 'truck', includeStops: false,
  }))
  const [errors, setErrors] = useState({})
  const set = (patch) => setValues((v) => ({ ...v, ...patch }))

  const submit = (e) => {
    e.preventDefault()
    if (isLoading) return // prevent duplicate submissions
    const found = validateRouteForm(values)
    setErrors(found)
    if (Object.keys(found).length === 0) onSubmit(buildPayload(values))
  }

  const swap = () => set({ origin: values.destination, destination: values.origin })

  return (
    <form onSubmit={submit} noValidate className="card space-y-4 p-4 sm:p-5" aria-label="Route search">
      <div className="relative space-y-4">
        <LocationInput label="Origin" name="origin" placeholder="e.g. Dallas, TX" value={values.origin} onChange={(origin) => set({ origin })} error={errors.origin} marker="A" />
        <LocationInput label="Destination" name="destination" placeholder="e.g. Denver, CO" value={values.destination} onChange={(destination) => set({ destination })} error={errors.destination} marker="B" />
        {/* Sits on the right edge of the gap between the two fields. */}
        <button
          type="button"
          onClick={swap}
          title="Swap origin and destination"
          aria-label="Swap origin and destination"
          className="press group absolute right-0 top-1/2 z-10 flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-full border border-slate-200 bg-white text-slate-500 shadow-sm hover:border-teal-brand hover:text-teal-brand"
        >
          <ArrowDownUp aria-hidden className="h-4 w-4 transition-transform duration-300 group-hover:rotate-180" />
        </button>
      </div>

      <div className="grid grid-cols-1 gap-3 min-[360px]:grid-cols-2">
        <div className="min-w-0">
          <label htmlFor="departure-date" className="field-label">Departure date</label>
          <div className="group relative">
            <CalendarDays aria-hidden className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400 transition-colors group-focus-within:text-teal-brand" />
            <input id="departure-date" type="date" className="field-input pl-9 pr-2" value={values.date} aria-invalid={!!errors.date} onChange={(e) => set({ date: e.target.value })} />
          </div>
          {errors.date && <p className="field-error">{errors.date}</p>}
        </div>
        <div className="min-w-0">
          <label htmlFor="departure-time" className="field-label">Departure time</label>
          <div className="group relative">
            <Clock aria-hidden className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400 transition-colors group-focus-within:text-teal-brand" />
            <input id="departure-time" type="time" className="field-input pl-9 pr-2" value={values.time} aria-invalid={!!errors.time} onChange={(e) => set({ time: e.target.value })} />
          </div>
          {errors.time && <p className="field-error">{errors.time}</p>}
        </div>
      </div>
      <p className="-mt-2 text-xs leading-relaxed text-slate-500">Times are in your local time zone ({localTimeZoneName()}).</p>

      <div>
        <label htmlFor="load-weight" className="field-label">Truck load weight (lbs)</label>
        <div className="group relative">
          <Weight aria-hidden className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400 transition-colors group-focus-within:text-teal-brand" />
          <input id="load-weight" type="number" inputMode="numeric" min="1" step="100" className="field-input pl-9 pr-12 tabular-nums" value={values.loadWeight} aria-invalid={!!errors.loadWeight} onChange={(e) => set({ loadWeight: e.target.value })} />
          <span aria-hidden className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-xs font-medium text-slate-400">lbs</span>
        </div>
        {errors.loadWeight && <p className="field-error">{errors.loadWeight}</p>}
      </div>

      <div>
        <label htmlFor="vehicle-mode" className="field-label">Vehicle type (routing mode)</label>
        <div className="group relative">
          <Truck aria-hidden className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400 transition-colors group-focus-within:text-teal-brand" />
          <select id="vehicle-mode" className="field-input pl-9" value={values.vehicleMode} aria-invalid={!!errors.vehicleMode} onChange={(e) => set({ vehicleMode: e.target.value })}>
          {VEHICLE_MODES.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}
          </select>
        </div>
        {errors.vehicleMode && <p className="field-error">{errors.vehicleMode}</p>}
      </div>

      <fieldset>
        <legend className="field-label flex items-center gap-1.5"><Gauge aria-hidden className="h-3.5 w-3.5 text-slate-500" />Weather checkpoint interval</legend>
        <div className="grid grid-cols-3 gap-2" role="radiogroup">
          {CHECKPOINT_INTERVALS.map((n) => (
            <label key={n} className={`press flex h-11 cursor-pointer select-none items-center justify-center rounded-lg border text-sm font-medium has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-teal-brand ${Number(values.interval) === n ? 'border-teal-brand bg-teal-50 font-semibold text-teal-900 shadow-sm' : 'border-slate-200 text-slate-600 hover:border-slate-300 hover:bg-slate-50 hover:text-slate-800'}`}>
              <input type="radio" name="interval" value={n} className="sr-only" checked={Number(values.interval) === n} onChange={() => set({ interval: n })} />
              {n} mi
            </label>
          ))}
        </div>
        {errors.interval && <p className="field-error">{errors.interval}</p>}
      </fieldset>

      <label className="press flex cursor-pointer items-start gap-3 rounded-lg border border-slate-200 p-3 text-sm hover:border-slate-300 hover:bg-slate-50 has-[:checked]:border-teal-brand has-[:checked]:bg-teal-50 has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-teal-brand">
        <input type="checkbox" className="mt-0.5 h-4 w-4 shrink-0 cursor-pointer accent-teal-700 focus-visible:outline-none" checked={values.includeStops} onChange={(e) => set({ includeStops: e.target.checked })} />
        <span>
          <span className="font-medium text-slate-800">Include rest breaks &amp; fuel stops</span>
          <span className="mt-0.5 block text-xs leading-relaxed text-slate-500">Simulates US hours-of-service breaks and fuel stops; delays ETAs and the weather checked after each stop. A planning aid, not a compliance tool.</span>
        </span>
      </label>

      <button type="submit" disabled={isLoading} className="press flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-navy-900 px-4 text-sm font-semibold text-on-brand shadow-sm hover:bg-navy-800 hover:shadow-md disabled:cursor-not-allowed disabled:opacity-70 dark:bg-teal-700 dark:hover:bg-teal-600">
        {isLoading ? <><Spinner /> Analyzing routes…</> : <><RouteIcon aria-hidden className="h-4 w-4" /> Analyze Routes</>}
      </button>
    </form>
  )
}

export default memo(RouteForm)

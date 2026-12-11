import { useEffect, useId, useRef, useState } from 'react'
import { MapPin, X } from 'lucide-react'
import Spinner from '../../components/ui/Spinner'
import { useLocationSuggestions } from './useLocationSuggestions'

/** Accessible combobox. `value` = {label, latitude?, longitude?}; picking a suggestion stores coordinates. */
export default function LocationInput({ label, value, onChange, error, placeholder, name, marker }) {
  const id = useId()
  const listId = `${id}-list`
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(-1)
  const wrapRef = useRef(null)
  const inputRef = useRef(null)
  const { data: raw, isFetching, isError } = useLocationSuggestions(value.label, open && value.latitude == null)
  const data = Array.isArray(raw) ? raw : [] // a misconfigured API URL can answer with HTML

  useEffect(() => {
    const close = (e) => wrapRef.current && !wrapRef.current.contains(e.target) && setOpen(false)
    document.addEventListener('pointerdown', close)
    return () => document.removeEventListener('pointerdown', close)
  }, [])

  const pick = (s) => {
    onChange({ label: s.label, latitude: s.latitude, longitude: s.longitude })
    setOpen(false)
    setActive(-1)
  }

  const onKeyDown = (e) => {
    if (!open || !data.length) return
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive((a) => (a + 1) % data.length) }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive((a) => (a <= 0 ? data.length - 1 : a - 1)) }
    else if (e.key === 'Enter' && active >= 0) { e.preventDefault(); pick(data[active]) }
    else if (e.key === 'Escape') { setOpen(false); setActive(-1) }
  }

  return (
    <div ref={wrapRef} className="relative">
      <label htmlFor={id} className="field-label">{label}</label>
      <div className="group relative">
        {/* A / B badge matches the origin / destination pins on the map. */}
        {marker ? (
          <span aria-hidden className={`pointer-events-none absolute left-2.5 top-1/2 flex h-5 w-5 -translate-y-1/2 items-center justify-center rounded-full text-[10px] font-bold text-on-brand ring-2 ring-white transition-transform group-focus-within:scale-110 ${marker === 'A' ? 'bg-navy-900 dark:bg-navy-700' : 'bg-teal-brand'}`}>{marker}</span>
        ) : (
          <MapPin aria-hidden className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400 transition-colors group-focus-within:text-teal-brand" />
        )}
        <input
          ref={inputRef}
          id={id}
          name={name}
          role="combobox"
          aria-expanded={open && data.length > 0}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-invalid={!!error}
          aria-describedby={error ? `${id}-err` : undefined}
          aria-activedescendant={active >= 0 ? `${id}-opt-${active}` : undefined}
          autoComplete="off"
          className="field-input pl-10 pr-10"
          placeholder={placeholder}
          value={value.label}
          onChange={(e) => { onChange({ label: e.target.value }); setOpen(true); setActive(-1) }}
          onFocus={() => setOpen(true)}
          onBlur={(e) => { if (!wrapRef.current?.contains(e.relatedTarget)) { setOpen(false); setActive(-1) } }}
          maxLength={300}
          enterKeyHint="search"
          onKeyDown={onKeyDown}
        />
        {isFetching ? (
          <Spinner className="absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
        ) : value.label && (
          <button
            type="button"
            aria-label={`Clear ${label.toLowerCase()}`}
            onClick={() => { onChange({ label: '' }); setActive(-1); inputRef.current?.focus() }}
            className="press absolute right-1.5 top-1/2 flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-md text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X aria-hidden className="h-4 w-4" />
          </button>
        )}
      </div>
      {open && data.length > 0 && (
        <ul id={listId} role="listbox" className="absolute z-30 mt-1.5 max-h-64 w-full overflow-auto rounded-xl border border-slate-200 bg-white p-1 shadow-xl ring-1 ring-black/5">
          {data.map((s, i) => (
            <li
              key={`${s.label}-${i}`}
              id={`${id}-opt-${i}`}
              role="option"
              aria-selected={i === active}
              onMouseDown={(e) => { e.preventDefault(); pick(s) }}
              onMouseEnter={() => setActive(i)}
              className={`flex cursor-pointer items-start gap-2.5 rounded-lg px-2.5 py-2.5 text-sm transition-colors ${i === active ? 'bg-teal-50 text-teal-900' : 'text-slate-700'}`}
            >
              <MapPin aria-hidden className={`mt-0.5 h-4 w-4 shrink-0 ${i === active ? 'text-teal-brand' : 'text-slate-400'}`} />
              <span className="min-w-0">{s.label}</span>
            </li>
          ))}
        </ul>
      )}
      {open && isError && <p className="mt-1 text-xs text-slate-500">Suggestions unavailable — you can still type a full address.</p>}
      {error && <p id={`${id}-err`} className="field-error">{error}</p>}
    </div>
  )
}

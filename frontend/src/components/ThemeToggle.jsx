import { Monitor, Moon, Sun } from 'lucide-react'
import { useTheme } from '../lib/theme'

const OPTIONS = [
  { value: 'light', label: 'Light', Icon: Sun },
  { value: 'dark', label: 'Dark', Icon: Moon },
  { value: 'system', label: 'System', Icon: Monitor },
]

/** Segmented light / dark / system switch for the (always dark) header. */
export default function ThemeToggle() {
  const { preference, setPreference } = useTheme()
  return (
    <div role="radiogroup" aria-label="Colour theme" className="flex items-center rounded-full bg-on-brand/10 p-0.5 ring-1 ring-on-brand/15">
      {OPTIONS.map(({ value, label, Icon }) => {
        const active = preference === value
        return (
          <button
            key={value}
            type="button"
            role="radio"
            aria-checked={active}
            title={`${label} theme`}
            onClick={() => setPreference(value)}
            className={`press flex h-8 w-8 items-center justify-center rounded-full focus-visible:outline-offset-0 ${active ? 'bg-on-brand text-navy-900 shadow-sm' : 'text-slate-300 hover:bg-on-brand/15 hover:text-on-brand'}`}
          >
            <Icon aria-hidden className="h-4 w-4" />
            <span className="sr-only">{label}</span>
          </button>
        )
      })}
    </div>
  )
}

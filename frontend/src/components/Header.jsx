import { CloudSun, Loader2, CheckCircle2, CircleAlert, Radar } from 'lucide-react'
import ThemeToggle from './ThemeToggle'

// Header is navy in both themes, so its status colours are fixed (not theme-remapped shades).
const STATUS = {
  idle: { text: 'Ready — enter a trip to analyze', Icon: Radar, cls: 'text-[#cbd5e1]' },
  loading: { text: 'Analyzing routes & forecasts…', Icon: Loader2, cls: 'text-amber-300', spin: true },
  success: { text: 'Analysis complete', Icon: CheckCircle2, cls: 'text-emerald-300' },
  error: { text: 'Analysis failed', Icon: CircleAlert, cls: 'text-red-300' },
}

export default function Header({ status }) {
  const { text, Icon, cls, spin } = STATUS[status]
  return (
    <header className="sticky top-0 z-40 bg-navy-900 text-on-brand shadow-md dark:bg-navy-950 dark:shadow-black/40">
      <div className="mx-auto flex max-w-[1600px] items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <div className="flex min-w-0 items-center gap-3">
          <span aria-hidden className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-teal-400/20 ring-1 ring-teal-300/40"><CloudSun className="h-5 w-5 text-teal-200" /></span>
          <div className="min-w-0">
            <p className="truncate text-lg font-bold leading-tight tracking-tight">WeatherRoute</p>
            <h1 className="truncate text-xs font-medium text-[#cbd5e1]">Route planning · weather-aware truck routing</h1>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-2 sm:gap-3">
          <p role="status" aria-live="polite" title={text} className={`flex items-center gap-2 rounded-full bg-on-brand/10 p-2 text-xs font-medium sm:px-3 sm:py-1.5 ${cls}`}>
            <Icon aria-hidden className={`h-4 w-4 shrink-0 ${spin ? 'animate-spin' : ''}`} /> <span className="max-sm:sr-only">{text}</span>
          </p>
          <ThemeToggle />
        </div>
      </div>
    </header>
  )
}

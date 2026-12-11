import { useEffect, useSyncExternalStore } from 'react'

// Theme preference: 'light' | 'dark' | 'system' (stored), resolved to 'light' | 'dark' on <html class="dark">.
// index.html applies the stored choice before first paint, so there is no light flash in dark mode.
const KEY = 'weatherroute-theme'
const media = () => window.matchMedia?.('(prefers-color-scheme: dark)')
const listeners = new Set()

function readPreference() {
  try { return localStorage.getItem(KEY) || 'system' } catch { return 'system' }
}
function resolve(pref) {
  return pref === 'system' ? (media()?.matches ? 'dark' : 'light') : pref
}
function apply() {
  const dark = resolve(readPreference()) === 'dark'
  document.documentElement.classList.toggle('dark', dark)
  listeners.forEach((l) => l())
}

export function setThemePreference(pref) {
  try { localStorage.setItem(KEY, pref) } catch { /* private mode: in-memory only for this page */ }
  apply()
}

function subscribe(cb) {
  listeners.add(cb)
  const mq = media()
  const onSystem = () => readPreference() === 'system' && apply()
  mq?.addEventListener?.('change', onSystem)
  return () => { listeners.delete(cb); mq?.removeEventListener?.('change', onSystem) }
}
const snapshot = () => `${readPreference()}|${document.documentElement.classList.contains('dark') ? 'dark' : 'light'}`

/** { preference, theme, setPreference } — re-renders on change, including OS changes while on "system". */
export function useTheme() {
  const [preference, theme] = useSyncExternalStore(subscribe, snapshot, () => 'system|light').split('|')
  useEffect(() => { apply() }, [])
  return { preference, theme, setPreference: setThemePreference }
}

/** Colours for recharts (SVG attributes cannot use the CSS variables). */
export function useChartColors() {
  const { theme } = useTheme()
  return theme === 'dark'
    ? { grid: '#26354f', tick: '#94a3b8', cursor: 'rgba(148,163,184,0.12)', tooltip: { background: '#111a2b', border: '1px solid #26354f', borderRadius: 8, color: '#e8edf4' } }
    : { grid: '#e2e8f0', tick: '#64748b', cursor: 'rgba(15,23,42,0.05)', tooltip: { background: '#fff', border: '1px solid #e2e8f0', borderRadius: 8, color: '#0f172a' } }
}

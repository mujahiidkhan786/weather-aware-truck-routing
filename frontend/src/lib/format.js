export const formatMiles = (m) => (m == null ? '—' : `${m >= 100 ? Math.round(m) : m.toFixed(1)} mi`)

export function formatDuration(minutes) {
  if (minutes == null) return '—'
  const total = Math.round(minutes)
  const h = Math.floor(total / 60)
  const m = total % 60
  return h ? `${h} h ${String(m).padStart(2, '0')} min` : `${m} min`
}

export function formatDateTime(iso, opts = {}) {
  if (!iso) return '—'
  return new Intl.DateTimeFormat(undefined, {
    weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', ...opts,
  }).format(new Date(iso))
}

export const formatTimeOnly = (iso) =>
  iso ? new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' }).format(new Date(iso)) : '—'

export const formatNumber = (v, digits = 1) => (v == null ? 'n/a' : Number(v).toFixed(digits))
export const localTimeZoneName = () => Intl.DateTimeFormat().resolvedOptions().timeZone

// Single source of truth for risk vocabulary on the client.
export const RISK_LEVELS = ['low', 'moderate', 'high', 'severe', 'no_travel']

export const RISK = {
  low: { key: 'low', label: 'Low', value: 1, color: '#15803d', soft: '#dcfce7', text: '#14532d' },
  moderate: { key: 'moderate', label: 'Moderate', value: 2, color: '#ca8a04', soft: '#fef9c3', text: '#713f12' },
  high: { key: 'high', label: 'High', value: 3, color: '#ea580c', soft: '#ffedd5', text: '#7c2d12' },
  severe: { key: 'severe', label: 'Severe', value: 4, color: '#dc2626', soft: '#fee2e2', text: '#7f1d1d' },
  no_travel: { key: 'no_travel', label: 'No Travel', value: 5, color: '#7e22ce', soft: '#f3e8ff', text: '#581c87' },
}
export const UNKNOWN_RISK = { key: 'unknown', label: 'No data', value: null, color: '#94a3b8', soft: '#f1f5f9', text: '#334155' }

export const riskInfo = (key) => (key && RISK[key]) || UNKNOWN_RISK

// Distinct from risk colours so route lines are never confused with risk.
export const ROUTE_COLORS = ['#2563eb', '#0e7490', '#b45309']
export const routeColor = (index) => ROUTE_COLORS[(index - 1) % ROUTE_COLORS.length] || ROUTE_COLORS[0]

/** Distance-weighted average risk (1–5) -> "1.42 · Low". */
export function formatAverageRisk(avg) {
  if (avg == null) return 'n/a'
  const nearest = RISK_LEVELS[Math.min(4, Math.max(0, Math.round(avg) - 1))]
  return `${avg.toFixed(2)} · ${RISK[nearest].label}`
}

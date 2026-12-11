import { riskInfo } from '../../lib/risk'

export default function RiskBadge({ risk, className = '' }) {
  const info = riskInfo(risk)
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-semibold ${className}`}
      style={{ background: info.soft, color: info.text }}
    >
      <span aria-hidden className="h-2 w-2 rounded-full" style={{ background: info.color }} />
      {info.label}
    </span>
  )
}

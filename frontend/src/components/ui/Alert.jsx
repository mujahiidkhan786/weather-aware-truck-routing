import { AlertTriangle, Info, OctagonAlert } from 'lucide-react'

const STYLES = {
  error: { cls: 'border-red-200 bg-red-50 text-red-900', Icon: OctagonAlert },
  warning: { cls: 'border-amber-200 bg-amber-50 text-amber-900', Icon: AlertTriangle },
  info: { cls: 'border-sky-200 bg-sky-50 text-sky-900', Icon: Info },
  danger: { cls: 'border-purple-300 bg-purple-50 text-purple-900', Icon: OctagonAlert },
}

export default function Alert({ tone = 'info', title, children, className = '' }) {
  const { cls, Icon } = STYLES[tone]
  return (
    <div role={tone === 'error' ? 'alert' : 'status'} className={`flex gap-2.5 rounded-xl border p-3 text-sm ${cls} ${className}`}>
      <Icon aria-hidden className="mt-0.5 h-4 w-4 shrink-0" />
      <div className="min-w-0">
        {title && <p className="font-semibold">{title}</p>}
        <div className={title ? 'mt-0.5' : ''}>{children}</div>
      </div>
    </div>
  )
}

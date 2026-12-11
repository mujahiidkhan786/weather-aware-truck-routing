import { memo } from 'react'
import { Award, Info } from 'lucide-react'
import Alert from '../../components/ui/Alert'
import RouteCard from './RouteCard'
import { formatDuration } from '../../lib/format'

function RouteComparison({ analysis, selectedId, onSelect }) {
  const { routes, recommendation, warnings } = analysis
  const recommended = routes.find((r) => r.id === recommendation.recommended_route_id)
  const shownWarnings = [...recommendation.warnings, ...warnings.filter((w) => !w.startsWith('Routes come from'))]
  const noTravel = recommendation.warnings.filter((w) => w.includes('No Travel'))
  const other = shownWarnings.filter((w) => !noTravel.includes(w))

  return (
    <section aria-labelledby="routes-heading" className="space-y-3">
      <h2 id="routes-heading" className="text-sm font-semibold uppercase tracking-wide text-slate-500">Route options</h2>

      {recommended && (
        <div className="rounded-xl border border-teal-200 bg-teal-50 p-3 text-sm text-teal-950">
          <p className="flex items-center gap-1.5 font-semibold"><Award aria-hidden className="h-4 w-4" /> {recommended.name} recommended</p>
          <p className="mt-1">{recommendation.reason}</p>
          <p className="mt-1 text-xs text-teal-900/80">
            Ranking order: Severe miles → High-risk miles → average risk → travel time ({formatDuration(recommended.duration_minutes)} for this route).
          </p>
        </div>
      )}

      {noTravel.map((w) => <Alert key={w} tone="danger" title="No Travel conditions">{w}</Alert>)}
      {other.map((w) => <Alert key={w} tone="warning">{w}</Alert>)}

      <div className="space-y-3">
        {routes.map((r) => <RouteCard key={r.id} route={r} selected={r.id === selectedId} onSelect={onSelect} />)}
      </div>

      <p className="flex gap-1.5 text-xs text-slate-500">
        <Info aria-hidden className="mt-0.5 h-3.5 w-3.5 shrink-0" />
        Routes use Geoapify's selected vehicle mode with that mode's fixed limits; your exact truck dimensions and load weight are not sent to the router, so legality for your vehicle is not verified.
      </p>
    </section>
  )
}

export default memo(RouteComparison)

import { Suspense, lazy, useCallback, useDeferredValue, useEffect, useMemo, useRef, useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Route as RouteIcon } from 'lucide-react'
import Header from '../components/Header'
import Alert from '../components/ui/Alert'
import Spinner from '../components/ui/Spinner'
import { analyzeRoutes, errorMessage } from '../lib/api'
import { routeColor } from '../lib/risk'
import RouteForm from '../features/route-planner/RouteForm'
import RouteComparison from '../features/routes/RouteComparison'
import ForecastPanel from '../features/weather/ForecastPanel'
import { useRouteForecast } from '../features/weather/useRouteForecast'
import MapUnavailable from '../features/map/MapUnavailable'
import { RiskKeyStrip } from '../features/map/MapLegend'

// Leaflet (+ heat plugin) is loaded only when the dashboard renders the map.
// Charts (recharts) are only needed after an analysis exists.
import StopsList from '../features/routes/StopsList'
const RiskBreakdown = lazy(() => import('../features/routes/RiskBreakdown'))
const RouteCompareChart = lazy(() => import('../features/routes/RouteCompareChart'))
const MapPanel = lazy(() => import('../features/map/MapPanel'))

const HAS_MAP_KEY = !!import.meta.env.VITE_GEOAPIFY_API_KEY

export default function Dashboard() {
  const mutation = useMutation({ mutationFn: analyzeRoutes })
  const analysis = mutation.data
  const [selectedId, setSelectedId] = useState(null)
  const [activeCheckpointId, setActiveCheckpointId] = useState(null)
  const [layer, setLayer] = useState('rain')
  const [hour, setHour] = useState(0)
  const [heatVisible, setHeatVisible] = useState(true)
  const deferredHour = useDeferredValue(hour) // keep the slider responsive while the heatmap updates
  const mapRef = useRef(null)

  // New analysis -> select the recommended route and reset the forecast slider.
  useEffect(() => {
    if (!analysis) return
    setSelectedId(analysis.recommendation.recommended_route_id ?? analysis.routes[0]?.id ?? null)
    setActiveCheckpointId(null)
    setHour(0)
    // Stacked (phone/tablet) layout: bring the map into view so the result is visible without hunting for it.
    if (window.matchMedia?.('(max-width: 1023px)').matches) mapRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'start' })
  }, [analysis])

  const selectedRoute = useMemo(() => analysis?.routes.find((r) => r.id === selectedId) ?? null, [analysis, selectedId])
  const activeCheckpoint = useMemo(() => selectedRoute?.checkpoints.find((c) => c.id === activeCheckpointId) ?? null, [selectedRoute, activeCheckpointId])
  // Keyed on the route that is actually shown, so a stale id never keeps an old heatmap on the map.
  const forecastQuery = useRouteForecast(selectedRoute?.id ?? null)
  const forecast = selectedRoute ? forecastQuery.data : undefined

  const selectRoute = useCallback((id) => { setSelectedId(id); setActiveCheckpointId(null) }, [])
  const toggleHeat = useCallback(() => setHeatVisible((v) => !v), [])
  const status = mutation.isPending ? 'loading' : mutation.isError ? 'error' : analysis ? 'success' : 'idle'

  return (
    <div className="flex min-h-full flex-col">
      <Header status={status} />
      {/* Below lg both columns dissolve (`contents`) into one stack ordered: form, map, forecast slider, routes, details —
          so the slider sits right under the map it controls. From lg up it is a sidebar + map layout. */}
      <main className="mx-auto grid w-full max-w-[1600px] flex-1 grid-cols-1 items-start gap-4 px-3 py-4 sm:gap-5 sm:px-6 sm:py-5 lg:grid-cols-[22rem_minmax(0,1fr)] xl:grid-cols-[24rem_minmax(0,1fr)]">
        <div className="max-lg:contents lg:sticky lg:top-[5.25rem] lg:max-h-[calc(100dvh-6.5rem)] lg:space-y-5 lg:self-start lg:overflow-y-auto lg:overscroll-contain lg:rounded-2xl">
          <div className="min-w-0 space-y-5 max-lg:order-1">
            <RouteForm onSubmit={mutation.mutate} isLoading={mutation.isPending} />
            {mutation.isError && <Alert tone="error" title="Could not analyze routes">{errorMessage(mutation.error)}</Alert>}
            {mutation.isPending && !analysis && (
              <div className="card flex items-center gap-3 p-4 text-sm text-slate-600"><Spinner className="h-5 w-5 shrink-0 text-teal-700" /> Fetching routes, ETAs and forecasts… this can take 10–30 seconds for long trips.</div>
            )}
          </div>
          {analysis && <div className="min-w-0 max-lg:order-4"><RouteComparison analysis={analysis} selectedId={selectedId} onSelect={selectRoute} /></div>}
        </div>

        <div className="min-w-0 max-lg:contents lg:space-y-5">
          <section ref={mapRef} aria-label="Map" className="card min-w-0 scroll-mt-20 overflow-hidden max-lg:order-2">
            <div className="h-[55svh] min-h-[18rem] max-h-[40rem] sm:h-[60svh] lg:h-[calc(100dvh-12rem)] lg:min-h-[28rem] lg:max-h-[52rem]">
              {HAS_MAP_KEY ? (
                <Suspense fallback={<div className="flex h-full items-center justify-center"><Spinner className="h-6 w-6 text-teal-700" /></div>}>
                  <MapPanel
                    analysis={analysis} selectedRoute={selectedRoute} selectedId={selectedId} onSelectRoute={selectRoute}
                    activeCheckpoint={activeCheckpoint} onSelectCheckpoint={setActiveCheckpointId}
                    forecast={forecast} layer={layer} hour={deferredHour} heatVisible={heatVisible}
                  />
                </Suspense>
              ) : <MapUnavailable />}
            </div>
            {analysis && <RiskKeyStrip />}
            {!analysis && (
              <p className="flex items-start gap-2 border-t border-slate-100 px-4 py-3 text-sm text-slate-500"><RouteIcon aria-hidden className="mt-0.5 h-4 w-4 shrink-0" /> Enter a trip and press “Analyze Routes” to compare three weather-scored routes.</p>
            )}
          </section>

          {analysis && selectedRoute && (
            <>
              <div className="min-w-0 max-lg:order-3">
                <ForecastPanel
                  forecastQuery={forecastQuery} layer={layer} onLayerChange={setLayer} hour={hour} onHourChange={setHour}
                  visible={heatVisible} onToggleVisible={toggleHeat} departure={analysis.departure_time}
                />
              </div>
              <div className="min-w-0 space-y-5 max-lg:order-5">
              <section aria-labelledby="detail-heading" className="card space-y-4 p-4 sm:p-5">
                <div className="flex flex-wrap items-center gap-2">
                  <span aria-hidden className="h-3 w-8 rounded-full" style={{ background: routeColor(selectedRoute.index) }} />
                  <h2 id="detail-heading" className="text-base font-semibold text-ink">{selectedRoute.name} details</h2>
                  {selectedRoute.is_recommended && <span className="ml-auto rounded-full bg-teal-700 px-2.5 py-0.5 text-xs font-semibold text-on-brand">Recommended</span>}
                </div>
                <Suspense fallback={<Spinner className="h-5 w-5 text-teal-700" />}><RiskBreakdown route={selectedRoute} interval={analysis.checkpoint_interval_miles} /></Suspense>
              </section>
              <StopsList route={selectedRoute} />
              <section className="card p-4 sm:p-5"><Suspense fallback={<Spinner className="h-5 w-5 text-teal-700" />}><RouteCompareChart routes={analysis.routes} /></Suspense></section>
              </div>
            </>
          )}
        </div>
      </main>
    </div>
  )
}

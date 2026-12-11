import { render, waitFor } from '@testing-library/react'
import { beforeAll, describe, expect, it, vi } from 'vitest'

// leaflet.heat needs a real <canvas>; replace it with a recorder so the rest of the Leaflet wiring runs for real.
const heatCalls = []
vi.mock('leaflet.heat', async () => {
  const { default: L } = await import('leaflet')
  L.HeatLayer = L.Layer.extend({
    initialize(latlngs, options) { this._latlngs = latlngs; L.setOptions(this, options) },
    setLatLngs(p) { this._latlngs = p; heatCalls.push(p.length); return this },
    setOptions(o) { L.setOptions(this, o); return this },
    onAdd() {}, onRemove() {},
  })
  L.heatLayer = (l, o) => new L.HeatLayer(l, o)
  return {}
})

beforeAll(() => {
  globalThis.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} }
})

const cp = (i, risk) => ({
  id: `cp${i}`, sequence: i, latitude: 40 + i * 0.1, longitude: -100 + i * 0.5, distance_miles: i * 25, eta: '2026-03-11T14:00:00Z',
  is_origin: i === 0, is_destination: i === 2, overall_risk: risk, wind_risk: risk, rain_risk: 'low', snow_risk: 'low', load_rule: '',
  weather: { available: true, wind_mph: 10, rain_in_per_hr: 0, snow_in_per_hr: 0, forecast_time: null, note: '' },
})
const route = (i, rec = false) => ({
  id: `r${i}`, index: i, name: `Route ${i}`, is_recommended: rec,
  geometry: [[-100, 40 + i * 0.1], [-99.5, 40.1 + i * 0.1], [-99, 40.2 + i * 0.1]],
  checkpoints: [cp(0, 'low'), cp(1, 'severe'), cp(2, null)],
})
const analysis = {
  origin: { label: 'A', latitude: 40, longitude: -100 }, destination: { label: 'B', latitude: 40.2, longitude: -99 },
  routes: [route(1), route(2, true), route(3)],
}
const forecast = {
  points: [
    { lat: 40, lon: -100, kind: 'checkpoint', wind_mph: [30, 50], rain_in_per_hr: [0, 0.6], snow_in_per_hr: [0, 0] },
    { lat: 40.3, lon: -99.5, kind: 'corridor', wind_mph: [null, 10], rain_in_per_hr: [0, 0], snow_in_per_hr: [0, 0] },
  ],
}

describe('MapPanel (Leaflet wiring)', () => {
  it('draws all routes, risk-coloured checkpoints, markers and the heat layer, and reacts to selection', async () => {
    vi.stubEnv('VITE_GEOAPIFY_API_KEY', 'test-key')
    const { default: MapPanel } = await import('./MapPanel')
    const onSelectCheckpoint = vi.fn()
    const base = {
      analysis, selectedRoute: analysis.routes[1], selectedId: 'r2', onSelectRoute: vi.fn(), activeCheckpoint: null,
      onSelectCheckpoint, forecast, layer: 'wind', hour: 1, heatVisible: true,
    }
    const { container, rerender } = render(<MapPanel {...base} />)

    expect(container.querySelector('.leaflet-container')).toBeInTheDocument()
    const tiles = container.querySelector('.leaflet-tile-pane')
    expect(tiles).toBeInTheDocument()
    // 3 routes x (casing + line) polylines in the routes pane, 3 risk-coloured checkpoints, A/B markers
    await waitFor(() => expect(container.querySelectorAll('.leaflet-routes-pane path').length).toBe(6))
    expect(container.querySelectorAll('.leaflet-checkpoints-pane path').length).toBe(3)
    expect(container.querySelectorAll('.leaflet-marker-icon').length).toBe(2)
    expect(container.querySelector('[aria-label="Checkpoint risk legend"]')).toBeInTheDocument()
    // checkpoint colours come from the risk palette (severe = red, unknown = grey)
    const fills = [...container.querySelectorAll('.leaflet-checkpoints-pane path')].map((p) => p.getAttribute('fill'))
    expect(fills).toEqual(['#15803d', '#dc2626', '#94a3b8'])

    // heat layer receives only real, non-zero samples for the selected hour/layer (wind hour 1: 50 and 10 mph)
    await waitFor(() => expect(heatCalls.at(-1)).toBe(2))
    // forecast dots carry actual values
    expect(container.querySelectorAll('.leaflet-weatherDots-pane path').length).toBe(2)

    // selecting another route / hiding the heatmap does not throw and updates layers
    rerender(<MapPanel {...base} selectedId="r1" selectedRoute={analysis.routes[0]} heatVisible={false} />)
    await waitFor(() => expect(heatCalls.at(-1)).toBe(0))
    expect(container.querySelectorAll('.leaflet-weatherDots-pane path').length).toBe(0)
  })
})

import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import Dashboard from './Dashboard'
import * as api from '../lib/api'

vi.mock('../lib/api', async (orig) => ({
  ...(await orig()),
  searchLocations: vi.fn(async () => []),
  analyzeRoutes: vi.fn(),
  fetchRouteForecast: vi.fn(),
}))

// jsdom has no layout engine, so recharts' ResponsiveContainer would render nothing.
class RO { observe() {} unobserve() {} disconnect() {} }
globalThis.ResizeObserver = globalThis.ResizeObserver || RO

const checkpoint = (i, risk) => ({
  id: `cp${i}`, sequence: i, latitude: 40, longitude: -100 + i, distance_miles: i * 25, eta: '2026-03-11T14:00:00Z',
  is_origin: i === 0, is_destination: i === 2, wind_risk: risk, rain_risk: 'low', snow_risk: 'low', overall_risk: risk, load_rule: '',
  weather: { available: true, wind_mph: 10, rain_in_per_hr: 0, snow_in_per_hr: 0, forecast_time: '2026-03-11T14:00:00Z', note: '' },
})
const route = (i, over = {}) => ({
  id: `r${i}`, index: i, name: `Route ${i}`, rank: i, is_recommended: false, distance_miles: 100 + i, duration_minutes: 120 + i,
  arrival_time: '2026-03-11T16:00:00Z', eta_method: 'segment_annotations', average_risk: 1 + i / 10, has_no_travel: false,
  risk_miles: { low: 90, moderate: 5, high: 3, severe: i, no_travel: 0, unknown: 0 }, geometry: [[-100, 40], [-98, 40]],
  checkpoints: [checkpoint(0, 'low'), checkpoint(1, 'moderate'), checkpoint(2, 'low')], ...over,
})
const analysis = {
  id: 'a1', origin: { label: 'A', latitude: 40, longitude: -100 }, destination: { label: 'B', latitude: 40, longitude: -98 },
  departure_time: '2026-03-11T14:00:00Z', load_weight_lbs: 42000, checkpoint_interval_miles: 25,
  routes: [route(1), route(2, { is_recommended: true }), route(3, { has_no_travel: true, risk_miles: { low: 50, moderate: 0, high: 0, severe: 0, no_travel: 40, unknown: 0 } })],
  recommendation: { recommended_route_id: 'r2', reason: 'Route 2 is recommended: lower Severe miles.', warnings: ['Route 3 contains 40.0 mi of No Travel conditions.'], ranking: [] },
  warnings: ['Geoapify returned only 3 distinct routes.', "Routes come from Geoapify's 'truck' routing mode."],
}
const hours = Array.from({ length: 49 }, (_, h) => h)
const forecast = {
  hours: 48, departure_time: '2026-03-11T14:00:00Z', times: [], available_hours: hours.map((h) => h < 30), failed_locations: 0,
  points: [{ lat: 40, lon: -100, kind: 'checkpoint', distance_miles: 0, wind_mph: hours.map(() => 10), rain_in_per_hr: hours.map(() => 0), snow_in_per_hr: hours.map(() => 0) }],
}

const renderDashboard = () => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><Dashboard /></QueryClientProvider>,
)

async function analyze(user) {
  await user.type(screen.getByLabelText('Origin'), 'Dallas')
  await user.type(screen.getByLabelText('Destination'), 'Denver')
  await user.click(screen.getByRole('button', { name: /analyze routes/i }))
}

describe('Dashboard', () => {
  beforeEach(() => { vi.clearAllMocks(); api.fetchRouteForecast.mockResolvedValue(forecast) })

  it('renders the three route cards, recommendation, No Travel warning and detail panel after analysis', async () => {
    api.analyzeRoutes.mockResolvedValue(analysis)
    const user = userEvent.setup()
    renderDashboard()
    expect(screen.getByText('Ready — enter a trip to analyze')).toBeInTheDocument()
    await analyze(user)

    expect(await screen.findByText('Route 3')).toBeInTheDocument()
    expect(screen.getAllByRole('button', { pressed: undefined }).filter((b) => /^Route \d/.test(b.textContent))).toHaveLength(3)
    expect(screen.getByText('Route 2 recommended')).toBeInTheDocument()
    expect(screen.getByText('No Travel conditions')).toBeInTheDocument()
    expect(screen.getByText('Analysis complete')).toBeInTheDocument()
    // recommended route is auto-selected and its details are shown
    expect(await screen.findByText('Route 2 details')).toBeInTheDocument()
    expect(api.analyzeRoutes).toHaveBeenCalledTimes(1)
    expect(api.analyzeRoutes.mock.calls[0][0]).toMatchObject({ load_weight_lbs: 42000, checkpoint_interval_miles: 10, vehicle_mode: 'truck' })
  })

  it('switches the detail panel when another route is selected and loads that route\'s forecast', async () => {
    api.analyzeRoutes.mockResolvedValue(analysis)
    const user = userEvent.setup()
    renderDashboard()
    await analyze(user)
    await screen.findByText('Route 2 details')
    await user.click(screen.getAllByRole('button').find((b) => b.textContent.startsWith('Route 3')))
    expect(await screen.findByText('Route 3 details')).toBeInTheDocument()
    await waitFor(() => expect(api.fetchRouteForecast.mock.calls.map((c) => c[0])).toEqual(expect.arrayContaining(['r2', 'r3'])))
  })

  it('limits the forecast slider to the hours that have real data', async () => {
    api.analyzeRoutes.mockResolvedValue(analysis)
    const user = userEvent.setup()
    renderDashboard()
    await analyze(user)
    const slider = await screen.findByRole('slider', { name: /forecast time/i })
    expect(slider).toHaveAttribute('max', '29')
    expect(await screen.findByText(/only available for the first 29 h/i)).toBeInTheDocument()
    expect(screen.getByRole('radio', { name: /rainfall/i })).toBeChecked()
    await user.click(screen.getByRole('radio', { name: /wind/i }))
    expect(screen.getByRole('radio', { name: /wind/i })).toBeChecked()
    expect(screen.getByText(/Wind intensity/)).toBeInTheDocument()
  })

  it('shows a readable error when the API fails and re-enables the form', async () => {
    api.analyzeRoutes.mockRejectedValue({ response: { status: 502, data: { error: { code: 'upstream_error', message: 'Open-Meteo is temporarily unavailable.' } } } })
    const user = userEvent.setup()
    renderDashboard()
    await analyze(user)
    expect(await screen.findByText('Open-Meteo is temporarily unavailable.')).toBeInTheDocument()
    expect(screen.getByText('Analysis failed')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /analyze routes/i })).toBeEnabled()
  })

  it('shows the map-token notice instead of crashing when no Geoapify map key is configured', () => {
    renderDashboard()
    expect(screen.getByText('Map unavailable')).toBeInTheDocument()
  })
})

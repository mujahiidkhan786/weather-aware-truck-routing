import { describe, expect, it } from 'vitest'
import { buildPayload, defaultDeparture, validateRouteForm } from './validation'

const NOW = new Date('2026-03-10T12:00:00')
const valid = () => ({
  origin: { label: 'Dallas, TX', latitude: 32.78, longitude: -96.8 },
  destination: { label: 'Denver, CO', latitude: 39.74, longitude: -104.99 },
  date: '2026-03-11', time: '08:00', loadWeight: '42000', interval: 10,
})

describe('validateRouteForm', () => {
  it('accepts a valid form', () => expect(validateRouteForm(valid(), NOW)).toEqual({}))

  it('requires origin and destination', () => {
    const e = validateRouteForm({ ...valid(), origin: { label: '  ' }, destination: { label: '' } }, NOW)
    expect(e.origin).toMatch(/origin/i)
    expect(e.destination).toMatch(/destination/i)
  })

  it('rejects identical origin and destination (by label or by coordinates)', () => {
    expect(validateRouteForm({ ...valid(), destination: { label: ' dallas, tx ' } }, NOW).destination).toMatch(/different/i)
    const sameCoords = { ...valid(), destination: { label: 'Other label', latitude: 32.78, longitude: -96.8 } }
    expect(validateRouteForm(sameCoords, NOW).destination).toMatch(/different/i)
  })

  it('rejects missing or invalid departure date/time', () => {
    expect(validateRouteForm({ ...valid(), date: '' }, NOW).date).toBeTruthy()
    expect(validateRouteForm({ ...valid(), time: '' }, NOW).time).toBeTruthy()
    expect(validateRouteForm({ ...valid(), date: '2026-13-45' }, NOW).date).toBeTruthy()
    expect(validateRouteForm({ ...valid(), date: '2026-03-01' }, NOW).date).toMatch(/past/i)
    expect(validateRouteForm({ ...valid(), date: '2026-04-30' }, NOW).date).toMatch(/15 days/i)
  })

  it.each(['', '0', '-100', 'abc'])('rejects load weight %j', (w) => {
    expect(validateRouteForm({ ...valid(), loadWeight: w }, NOW).loadWeight).toBeTruthy()
  })

  it.each([10, 25, 50])('accepts interval %i', (n) => expect(validateRouteForm({ ...valid(), interval: n }, NOW).interval).toBeUndefined())
  it('rejects an unknown vehicle type', () => expect(validateRouteForm({ ...valid(), vehicleMode: 'spaceship' }, NOW).vehicleMode).toBeTruthy())

  it.each([5, 15, 100])('rejects interval %i', (n) => expect(validateRouteForm({ ...valid(), interval: n }, NOW).interval).toBeTruthy())
})

describe('buildPayload', () => {
  it('sends coordinates when an autocomplete suggestion was chosen and an ISO UTC time', () => {
    const p = buildPayload(valid())
    expect(p.origin).toEqual({ label: 'Dallas, TX', latitude: 32.78, longitude: -96.8 })
    expect(p.departure_time).toBe(new Date('2026-03-11T08:00').toISOString())
    expect(p.load_weight_lbs).toBe(42000)
    expect(p.checkpoint_interval_miles).toBe(10)
    expect(p.vehicle_mode).toBe('truck')
    expect(buildPayload({ ...valid(), vehicleMode: 'heavy_truck' }).vehicle_mode).toBe('heavy_truck')
    expect(p.include_stops).toBe(false)
    expect(buildPayload({ ...valid(), includeStops: true }).include_stops).toBe(true)
  })
  it('omits coordinates for free-typed text so the server geocodes it', () => {
    expect(buildPayload({ ...valid(), origin: { label: ' Somewhere ' } }).origin).toEqual({ label: 'Somewhere' })
  })
})

it('defaultDeparture is the next full hour', () => {
  expect(defaultDeparture(new Date('2026-03-10T12:20:00'))).toEqual({ date: '2026-03-10', time: '13:00' })
})

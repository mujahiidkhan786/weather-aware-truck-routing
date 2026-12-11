import { describe, expect, it } from 'vitest'
import { buildHeatGeoJSON, heatGradient, heatWeight, lastAvailableHour } from './weatherLayers'

describe('heatWeight', () => {
  it('anchors weights on risk thresholds', () => {
    expect(heatWeight('wind', 0)).toBe(0)
    expect(heatWeight('wind', 25)).toBe(0.25)
    expect(heatWeight('wind', 45)).toBe(0.75)
    expect(heatWeight('wind', 55)).toBe(1)
    expect(heatWeight('wind', 90)).toBe(1)
    expect(heatWeight('rain', 0.1)).toBe(0.25)
    expect(heatWeight('snow', 2)).toBe(0.75)
  })
  it('interpolates linearly within a band and is monotonic', () => {
    expect(heatWeight('wind', 30)).toBeCloseTo(0.375)
    let prev = -1
    for (let v = 0; v <= 60; v += 2.5) { const w = heatWeight('wind', v); expect(w).toBeGreaterThanOrEqual(prev); prev = w }
  })
  it('returns null for missing data', () => {
    expect(heatWeight('rain', null)).toBeNull()
    expect(heatWeight('rain', undefined)).toBeNull()
  })
})

describe('buildHeatGeoJSON', () => {
  const forecast = {
    points: [
      { lat: 1, lon: 2, kind: 'checkpoint', wind_mph: [10, 50], rain_in_per_hr: [0, 0.6], snow_in_per_hr: [null, 0] },
      { lat: 3, lon: 4, kind: 'corridor', wind_mph: [null, 20], rain_in_per_hr: [0.1, 0.2], snow_in_per_hr: [0, 0] },
    ],
  }
  it('uses the selected hour and layer', () => {
    const fc = buildHeatGeoJSON(forecast, 'wind', 1)
    expect(fc.features.map((f) => f.properties.value)).toEqual([50, 20])
    expect(fc.features[0].geometry.coordinates).toEqual([2, 1])
  })
  it('omits missing values rather than drawing them as zero', () => {
    expect(buildHeatGeoJSON(forecast, 'wind', 0).features).toHaveLength(1)
    expect(buildHeatGeoJSON(forecast, 'snow', 0).features).toHaveLength(1)
  })
  it('handles an empty forecast', () => expect(buildHeatGeoJSON(null, 'rain', 0).features).toEqual([]))
})

describe('heatGradient', () => {
  it('builds a 0..1 leaflet.heat gradient from the layer ramp', () => {
    const g = heatGradient('wind')
    expect(Object.keys(g).map(Number).sort((a, b) => a - b)).toEqual([0.12, 0.3, 0.55, 0.8, 1])
    expect(g[1]).toBe('#7f1d1d')
  })
})

describe('lastAvailableHour', () => {
  it('finds the last hour with data', () => {
    expect(lastAvailableHour({ available_hours: [true, true, true, false, false] })).toBe(2)
    expect(lastAvailableHour({ available_hours: [false, false] })).toBe(-1)
    expect(lastAvailableHour(undefined)).toBe(-1)
  })
})

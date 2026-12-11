// Heatmap layer configuration. Values are mapped to a 0..1 heat weight with a piecewise-linear
// scale anchored on the assessment's risk thresholds, so heat colour tracks risk category.
const SCALE_STOPS = [0, 0.25, 0.5, 0.75, 1]

export const WEATHER_LAYERS = {
  rain: {
    key: 'rain', label: 'Rainfall', field: 'rain_in_per_hr', unit: 'in/hr', decimals: 2,
    thresholds: [0, 0.1, 0.25, 0.5, 1.0],
    ramp: ['#dbeafe', '#93c5fd', '#3b82f6', '#1d4ed8', '#1e3a8a'],
  },
  wind: {
    key: 'wind', label: 'Wind', field: 'wind_mph', unit: 'mph', decimals: 0,
    thresholds: [0, 25, 35, 45, 55],
    ramp: ['#fef3c7', '#fcd34d', '#f97316', '#dc2626', '#7f1d1d'],
  },
  snow: {
    key: 'snow', label: 'Snowfall', field: 'snow_in_per_hr', unit: 'in/hr', decimals: 1,
    thresholds: [0, 0.5, 1.0, 2.0, 3.0],
    ramp: ['#e0e7ff', '#a5b4fc', '#6366f1', '#4338ca', '#312e81'],
  },
}
export const LAYER_KEYS = Object.keys(WEATHER_LAYERS)

/** Map a physical value to 0..1 heat weight (piecewise-linear across risk thresholds). */
export function heatWeight(layerKey, value) {
  if (value == null || Number.isNaN(value)) return null
  const t = WEATHER_LAYERS[layerKey].thresholds
  if (value <= t[0]) return 0
  if (value >= t[t.length - 1]) return 1
  for (let i = 1; i < t.length; i++) {
    if (value <= t[i]) {
      const f = (value - t[i - 1]) / (t[i] - t[i - 1])
      return SCALE_STOPS[i - 1] + f * (SCALE_STOPS[i] - SCALE_STOPS[i - 1])
    }
  }
  return 1
}

/** GeoJSON of real forecast sample points for one layer + hour. Missing data is omitted, never zero-filled. */
export function buildHeatGeoJSON(forecast, layerKey, hour) {
  const cfg = WEATHER_LAYERS[layerKey]
  const features = []
  for (const p of forecast?.points ?? []) {
    const value = p[cfg.field]?.[hour]
    const weight = heatWeight(layerKey, value)
    if (weight == null) continue
    features.push({
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [p.lon, p.lat] },
      properties: { value, weight, kind: p.kind },
    })
  }
  return { type: 'FeatureCollection', features }
}

/** Last forecast hour with data (slider upper bound). */
export function lastAvailableHour(forecast) {
  const flags = forecast?.available_hours ?? []
  for (let i = flags.length - 1; i >= 0; i--) if (flags[i]) return i
  return -1
}

/** leaflet.heat gradient (stops 0..1) from a layer's colour ramp. */
export function heatGradient(layerKey) {
  const ramp = WEATHER_LAYERS[layerKey].ramp
  return { 0.12: ramp[0], 0.3: ramp[1], 0.55: ramp[2], 0.8: ramp[3], 1: ramp[4] }
}

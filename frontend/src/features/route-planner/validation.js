export const CHECKPOINT_INTERVALS = [10, 25, 50]
// Geoapify routing modes (fixed vehicle limits per mode, see README).
export const VEHICLE_MODES = [
  { value: 'truck', label: 'Truck (22 t / 4.1 m)' },
  { value: 'heavy_truck', label: 'Heavy truck (40 t / 4.1 m)' },
  { value: 'medium_truck', label: 'Medium truck (7.5 t / 4.1 m)' },
  { value: 'light_truck', label: 'Light truck (3.5 t / 3.2 m)' },
  { value: 'long_truck', label: 'Long truck (up to 34 m)' },
  { value: 'truck_dangerous_goods', label: 'Dangerous goods truck' },
  { value: 'drive', label: 'Passenger car (not truck-specific)' },
]

/** Returns an object of field -> message. Empty object means valid. */
export function validateRouteForm(values, now = new Date()) {
  const errors = {}
  const origin = values.origin?.label?.trim() ?? ''
  const destination = values.destination?.label?.trim() ?? ''

  if (!origin) errors.origin = 'Enter an origin.'
  if (!destination) errors.destination = 'Enter a destination.'
  if (origin && destination) {
    const same = origin.toLowerCase() === destination.toLowerCase()
    const sameCoords =
      values.origin.latitude != null && values.destination.latitude != null &&
      Math.abs(values.origin.latitude - values.destination.latitude) < 1e-5 &&
      Math.abs(values.origin.longitude - values.destination.longitude) < 1e-5
    if (same || sameCoords) errors.destination = 'Destination must be different from the origin.'
  }

  const departure = parseDeparture(values.date, values.time)
  if (!values.date) errors.date = 'Choose a departure date.'
  else if (!values.time) errors.time = 'Choose a departure time.'
  else if (!departure) errors.date = 'Departure date/time is not valid.'
  else if (departure.getTime() < now.getTime() - 24 * 3600 * 1000) errors.date = 'Departure cannot be more than 24 hours in the past.'
  else if (departure.getTime() > now.getTime() + 15 * 24 * 3600 * 1000) errors.date = 'Forecasts are only available up to 15 days ahead.'

  const weight = Number(values.loadWeight)
  if (values.loadWeight === '' || values.loadWeight == null || !Number.isFinite(weight) || weight <= 0) {
    errors.loadWeight = 'Load weight must be a positive number of pounds.'
  } else if (weight > 200000) errors.loadWeight = 'Load weight looks too high (max 200,000 lb).'

  if (!CHECKPOINT_INTERVALS.includes(Number(values.interval))) errors.interval = 'Choose 10, 25 or 50 miles.'
  if (values.vehicleMode && !VEHICLE_MODES.some((m) => m.value === values.vehicleMode)) errors.vehicleMode = 'Choose a vehicle type.'
  return errors
}

/** Local date + time inputs -> Date (browser time zone) or null. */
export function parseDeparture(date, time) {
  if (!date || !time) return null
  const d = new Date(`${date}T${time}`)
  return Number.isNaN(d.getTime()) ? null : d
}

export function buildPayload(values) {
  const loc = (l) => ({
    label: l.label.trim(),
    ...(l.latitude != null && l.longitude != null ? { latitude: l.latitude, longitude: l.longitude } : {}),
  })
  return {
    origin: loc(values.origin),
    destination: loc(values.destination),
    departure_time: parseDeparture(values.date, values.time).toISOString(),
    load_weight_lbs: Math.round(Number(values.loadWeight)),
    checkpoint_interval_miles: Number(values.interval),
    vehicle_mode: values.vehicleMode || 'truck',
    include_stops: Boolean(values.includeStops),
  }
}

const pad = (n) => String(n).padStart(2, '0')
export function defaultDeparture(now = new Date()) {
  const d = new Date(now.getTime() + 3600 * 1000)
  d.setMinutes(0, 0, 0)
  return {
    date: `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`,
    time: `${pad(d.getHours())}:00`,
  }
}

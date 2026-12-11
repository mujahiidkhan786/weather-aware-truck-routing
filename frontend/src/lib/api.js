import axios from 'axios'

const client = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 90_000, // an analysis fans out to routing + weather providers
  headers: { 'Content-Type': 'application/json' },
})

/** DRF error details can nest (e.g. {origin: {label: [...]}}): collect the leaf messages. */
const leafMessages = (v) => (v && typeof v === 'object' ? Object.values(v).flatMap(leafMessages) : [String(v)])

/** Convert any axios failure into a short, user-facing message. */
export function errorMessage(error) {
  if (error?.code === 'ECONNABORTED') return 'The request timed out. Please try again.'
  if (!error?.response) return 'Cannot reach the server. Check your connection and that the API is running.'
  const body = error.response.data?.error
  if (body?.details && typeof body.details === 'object') {
    const first = Object.entries(body.details)[0]
    if (first) {
      const [field, msgs] = first
      return `${field.replace(/_/g, ' ')}: ${leafMessages(msgs).join(' ')}`
    }
  }
  return body?.message || `Request failed (HTTP ${error.response.status}).`
}

export async function searchLocations(query, signal) {
  const { data } = await client.get('/geocode/', { params: { q: query }, signal })
  return data
}

export async function analyzeRoutes(payload) {
  const { data } = await client.post('/routes/analyze/', payload)
  return data
}

export async function fetchRouteForecast(routeId, signal) {
  const { data } = await client.get(`/routes/${routeId}/forecast/`, { signal })
  return data
}
